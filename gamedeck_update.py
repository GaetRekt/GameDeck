"""GameDeck self-update from GitHub or Gitea releases.

Standalone on purpose (stdlib only, no ``gamedeck`` import at module level): if an
update ships a broken ``gamedeck`` package, ``main.py`` can still load this file to
report the failure and roll back automatically.

Pipeline
--------
check      releases API → newest release (stable, or pre-releases if chosen) that
           carries the plugin zip asset and is newer than the running version.
download   the asset is downloaded over HTTPS (size-capped) and verified:
             * with a configured Ed25519 public key: ``<asset>.sig`` is REQUIRED and
               must verify over the zip bytes (authenticity, not just integrity);
             * otherwise a SHA-256 is REQUIRED: GitHub's asset ``digest`` field, a
               ``<asset>.sha256`` companion or a ``SHA256SUMS`` asset.
           The zip is then inspected: ``GameDeck/`` root, plugin.json name/version
           matching the release, main.py, dist/index.js, gamedeck/ present; no absolute
           path, ``..``, link or special file; bounded entry count and size.
apply      files are swapped entry by entry inside the plugin folder with a journal:
           current → ``.gd-update/backup/<old>/``, staged → live. Any failure rolls the
           completed steps back. The previous version is kept for manual rollback.
verify     the new version is "pending" until its backend starts; if it cannot even be
           constructed, the previous version is restored automatically.

The running process keeps executing the old code until Decky/Steam restarts.
"""
import hashlib
import json
import os
import re
import secrets
import stat
import posixpath
import shutil
import threading
import time
import urllib.parse
import zipfile
from pathlib import Path

CONFIG_NAME = 'plugin-update.json'
WORK_DIR = '.gd-update'
RUNTIME_ENTRIES = ('main.py', 'gamedeck_update.py', 'gamedeck_launch.py', 'plugin.json', 'package.json', 'LICENSE', 'README.md', 'dist', 'gamedeck')
REQUIRED_ENTRIES = ('main.py', 'plugin.json', 'dist/index.js', 'gamedeck/__init__.py')
MAX_ASSET = 128 * 1024 * 1024
MAX_UNPACKED = 512 * 1024 * 1024
MAX_ENTRIES = 5000
CHECK_INTERVAL = 6 * 3600
DEFAULTS = {'provider': 'github', 'base_url': '', 'repo': '', 'channel': 'stable', 'asset_pattern': 'GameDeck*.zip',
            'public_key': '', 'auto_check': True, 'auto_install': False, 'auto_restart': True}
# What a list of releases is an answer to: changed since, the answer says nothing any more.
DISCOVERY_KEYS = ('provider', 'base_url', 'repo', 'channel', 'asset_pattern', 'public_key')
KEPT_KEYS = ('last_check', 'last_result', 'rejected')
_REPO = re.compile(r'^[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}$')
_REPO_PAGE = re.compile(r'^(.+?/[^/]+)/(?:releases|src|tree|issues|pulls|actions|wiki)(?:/.*)?$')   # A page of the repository, copied from the browser
_SEMVER = re.compile(r'^v?(\d+)\.(\d+)(?:\.(\d+))?(?:[-.]?([A-Za-z]+)\.?(\d+)?)?$')
_PRE_RANK = {'alpha': 0, 'a': 0, 'beta': 1, 'b': 1, 'pre': 2, 'preview': 2, 'rc': 3}


def semver_key(value):
    """Sortable key; a final release sorts after its pre-releases (2.2.0 > 2.2.0-rc1).
    None when the string is not a version (never guess an ordering)."""
    raw = str(value or '').strip()
    development = re.fullmatch(r'(.+)-dev\.(0|[1-9][0-9]{0,8})', raw)
    base = _SEMVER.match(development.group(1)) if development else None
    if development and (not base or (base.group(4) or '').lower() not in _PRE_RANK):
        development = None  # Preserve the existing plain 2.2.0-dev.70 prerelease form.
    m = base if development else _SEMVER.match(raw)
    if not m:
        return None
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    label = (m.group(4) or '').lower()
    # A reviewed RC sorts after its own test builds; development counters stay numeric.
    maturity = (0, int(development.group(2))) if development else (1, 0)
    if not label:
        return (major, minor, patch, 9, 0, *maturity)
    return (major, minor, patch, _PRE_RANK.get(label, 1), int(m.group(5) or 0), *maturity)


def is_newer(candidate, current):
    a, b = semver_key(candidate), semver_key(current)
    return a is not None and b is not None and a > b


def _open_parent_dir(path):
    parent = Path(path).parent
    flags = os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0) | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0)
    return os.open(str(parent), flags)


def _atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    dfd = _open_parent_dir(path)
    tmp = None
    try:
        payload = json.dumps(data, ensure_ascii=False, indent=1).encode('utf-8')
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0)
        for _ in range(16):
            tmp = f'.{path.name}.{secrets.token_hex(10)}.tmp'
            try:
                fd = os.open(tmp, flags, 0o600, dir_fd=dfd)
                break
            except FileExistsError:
                tmp = None
        else:
            raise FileExistsError(_tr(f'Impossible de créer un temporaire sûr pour {path.name}', f'Cannot create a safe temporary file for {path.name}'))
        try:
            with os.fdopen(fd, 'wb') as fh:
                fh.write(payload); fh.flush(); os.fsync(fh.fileno()); os.fchmod(fh.fileno(), 0o600)
            os.replace(tmp, path.name, src_dir_fd=dfd, dst_dir_fd=dfd); tmp = None
            try: os.fsync(dfd)
            except OSError: pass
        finally:
            if tmp is not None:
                try: os.unlink(tmp, dir_fd=dfd)
                except OSError: pass
    finally:
        os.close(dfd)


def _load_json(path, default, max_bytes=8 * 1024 * 1024, strict=False):
    """``strict``: a file that is there and cannot be read this time is an ``OSError``, for a caller about to write it back."""
    p = Path(path)
    try:
        dfd = _open_parent_dir(p)
        try:
            flags = os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0)
            fd = os.open(p.name, flags, dir_fd=dfd)
            try:
                st = os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_size > int(max_bytes):
                    return default
                with os.fdopen(fd, 'r', encoding='utf-8') as fh:
                    fd = -1
                    raw = fh.read(int(max_bytes) + 1)
                if len(raw.encode('utf-8')) > int(max_bytes):
                    return default
                data = json.loads(raw)
                return data if isinstance(data, type(default)) else default
            finally:
                if fd >= 0: os.close(fd)
        finally:
            os.close(dfd)
    except FileNotFoundError:
        return default
    except OSError:
        if strict:
            raise
        return default
    except (ValueError, UnicodeError):
        return default


def _tr(fr, en):
    """The message in the language of the screen — also when the ``gamedeck`` package is what an update broke: its choice
    is then read from the file it keeps (gamedeck/core/i18n.py)."""
    try:
        from gamedeck.core.i18n import tr
        return tr(fr, en)
    except Exception:
        try:
            lang = (Path(os.environ.get('DECKY_PLUGIN_SETTINGS_DIR') or '') / 'ui-language').read_text(encoding='utf-8')[:16]
        except (OSError, ValueError):
            lang = ''
        return en if lang.strip() and not lang.strip().lower().startswith('fr') else fr


def _redact_text(value):
    try:
        from gamedeck.core.redaction import redact_text
        return redact_text(value)
    except Exception:
        # Standalone fallback: this module must still be safe when an updated
        # ``gamedeck`` package is precisely what failed to import. Keep this
        # dependency-free and fail closed for the common secret surfaces.
        text = str(value or '')
        if not text:
            return text
        text = re.sub(r'(?i)\bBearer\s+[^\s,;]+', 'Bearer ********', text)
        def _url(m):
            raw = m.group(0)
            try:
                p = urllib.parse.urlsplit(raw)
                host = p.hostname or ''
                if ':' in host and not host.startswith('['):
                    host = f'[{host}]'
                if p.port is not None:
                    host = f'{host}:{p.port}'
                secret = {'token','access_token','refresh_token','authkey','api_key','apikey','passkey','password','passwd','secret','signature','sig','cookie','session','session_id','sid'}
                query = urllib.parse.urlencode([(k, '********' if k.casefold() in secret else v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)])
                return urllib.parse.urlunsplit((p.scheme, host, p.path, query, p.fragment))
            except Exception:
                return '[REDACTED_URL]'
        text = re.sub(r'https?://[^\s<>"\']+', _url, text)
        text = re.sub(r'(?i)\b(cookie|set-cookie)\s*:\s*[^\r\n]+', r'\1: ********', text)
        text = re.sub(r'(?i)\b(token|access_token|refresh_token|authkey|api_key|apikey|passkey|password|passwd|secret|signature|sig|session_id|sid)\s*=\s*[^\s&;,]+', r'\1=********', text)
        text = re.sub(r'(?i)magnet:\?[^\s]+', 'magnet:[REDACTED]', text)
        text = re.sub(r'(?<![A-Za-z0-9_])/home/[^/\s]+', '/home/<user>', text)
        return text


class UpdateError(RuntimeError):
    pass


class UpdateDeferred(UpdateError):
    """Verified update must not touch the live plugin tree while GameDeck is busy."""
    pass


class PluginUpdater:
    def __init__(self, plugin_root, settings_dir, current_version, log=None):
        self.root = Path(plugin_root)
        self.settings_dir = Path(settings_dir)
        self.current = str(current_version)
        self.log = log or (lambda level, msg: None)
        self.work = self.root / WORK_DIR
        self._lock = threading.RLock()
        self._config_lock = threading.RLock()   # Held from the read of the configuration to its write, never over the network
        self._stop_requested = threading.Event()
        self._apply_guard = None
        self._state = {'phase': 'idle', 'progress': 0, 'message': '', 'error': ''}

    def set_apply_guard(self, guard):
        """Install an optional final transaction guard.

        The caller may start a download while GameDeck is idle and become busy before
        verification finishes.  The guard is therefore evaluated immediately before
        the first live-file swap, not only before the network phase.
        """
        with self._lock:
            self._apply_guard = guard if callable(guard) else None

    def _ensure_apply_safe(self):
        guard = self._apply_guard
        if not callable(guard):
            return
        try:
            result = guard()
        except Exception as exc:
            raise UpdateDeferred(_tr(f'Installation différée : état GameDeck illisible ({type(exc).__name__})', f'Install postponed: state of GameDeck unreadable ({type(exc).__name__})')) from exc
        if isinstance(result, tuple):
            safe, why = bool(result[0]), str(result[1] if len(result) > 1 else '')
        else:
            safe, why = bool(result), ''
        if not safe:
            raise UpdateDeferred(_tr('Installation différée : ', 'Install postponed: ') + (why or _tr('GameDeck est occupé', 'GameDeck is busy')))

    def request_stop(self):
        """Cooperatively stop privileged update work before Decky unloads us.

        ``asyncio.to_thread`` cancellation cannot kill an already running worker.
        The flag is therefore checked at the transaction boundary and between
        entry swaps so no update can commit after the plugin generation is dead.
        """
        self._stop_requested.set()

    def _ensure_running(self):
        if self._stop_requested.is_set():
            raise UpdateError(_tr('Mise à jour annulée : plugin en cours de déchargement', 'Update cancelled: the plugin is being unloaded'))

    # ------------------------------------------------------------------ config
    @property
    def config_path(self):
        return self.settings_dir / CONFIG_NAME

    def config(self, strict=False):
        cfg = dict(DEFAULTS)
        # A pre-version follows the pre-versions until the player chooses: « stable » would show it none of its successors.
        if (semver_key(self.current) or (0, 0, 0, 9))[3] != 9:
            cfg['channel'] = 'prerelease'
        cfg.update({k: v for k, v in _load_json(self.config_path, {}, strict=strict).items() if k in DEFAULTS or k in KEPT_KEYS})
        return cfg

    def public_config(self):
        cfg = self.config()
        cfg['configured'] = bool(cfg.get('repo'))
        cfg['signed'] = bool(cfg.get('public_key'))
        return cfg

    def configure(self, patch):
        if not isinstance(patch, dict):
            return {'ok': False, 'error': _tr('Configuration invalide', 'Invalid configuration')}
        with self._config_lock:
            return self._configure(self.config(strict=True), patch)

    def _configure(self, cfg, patch):
        new = dict(cfg)
        for k in DEFAULTS:
            if k in patch:
                new[k] = patch[k]
        new['provider'] = str(new.get('provider') or 'github').lower()
        if new['provider'] not in ('github', 'gitea'):
            return {'ok': False, 'error': _tr('Fournisseur inconnu (github, gitea)', 'Unknown provider (github, gitea)')}
        repo = str(new.get('repo') or '').strip().strip('/')
        if repo.startswith(('https://', 'http://')):
            # Accept a pasted repository URL: https://host/owner/name(.git). It says its server too, whatever was kept.
            try:
                parts = urllib.parse.urlsplit(repo)
                host = (parts.hostname or '').lower()
            except ValueError:
                return {'ok': False, 'error': _tr('Dépôt attendu sous la forme propriétaire/nom', 'Repository expected as owner/name')}
            path = _REPO_PAGE.sub(r'\1', parts.path.strip('/')).removesuffix('.git')
            above, _, name = path.rpartition('/')
            above, _, owner = above.rpartition('/')
            repo = f'{owner}/{name}'
            if host in ('github.com', 'www.github.com'):
                new['provider'] = 'github'
            else:
                if new['provider'] == 'github':
                    new['provider'] = 'gitea'
                new['base_url'] = f'{parts.scheme}://{parts.netloc}' + (f'/{above}' if above else '')
        if repo and not _REPO.match(repo):
            return {'ok': False, 'error': _tr('Dépôt attendu sous la forme propriétaire/nom', 'Repository expected as owner/name')}
        new['repo'] = repo
        base = str(new.get('base_url') or '').strip().rstrip('/')
        if new['provider'] == 'github':
            base = ''
        elif repo:
            if not base.startswith('https://') or len(base) > 256:
                return {'ok': False, 'error': _tr('Adresse HTTPS de l’instance Gitea requise', 'HTTPS address of the Gitea instance required')}
            host = urllib.parse.urlsplit(base).netloc
            if not host or '@' in host:
                return {'ok': False, 'error': _tr('Adresse d’instance invalide', 'Invalid instance address')}
        new['base_url'] = base
        new['channel'] = 'prerelease' if str(new.get('channel')) == 'prerelease' else 'stable'
        pattern = str(new.get('asset_pattern') or DEFAULTS['asset_pattern']).strip()
        if not re.fullmatch(r'[A-Za-z0-9_.*?\-]{1,80}', pattern):
            return {'ok': False, 'error': _tr('Motif de fichier invalide', 'Invalid file pattern')}
        new['asset_pattern'] = pattern
        key = str(new.get('public_key') or '').strip().lower()
        if key and not re.fullmatch(r'[0-9a-f]{64}', key):
            return {'ok': False, 'error': _tr('Clé publique Ed25519 attendue en hexadécimal (64 caractères)', 'Ed25519 public key expected in hexadecimal (64 characters)')}
        new['public_key'] = key
        new['auto_check'] = bool(new.get('auto_check'))
        new['auto_install'] = bool(new.get('auto_install'))
        new['auto_restart'] = bool(new.get('auto_restart'))
        # Unattended installation necessarily performs periodic checks. An explicit
        # request to disable checks wins and disables unattended installation; enabling
        # unattended installation implicitly enables checks.
        if 'auto_install' in patch and bool(patch.get('auto_install')):
            if not new.get('public_key'):
                return {'ok': False, 'error': _tr('Installation automatique : configurer d’abord la clé publique Ed25519 des versions signées', 'Automatic install: set the Ed25519 public key of the signed versions first')}
            new['auto_install'] = True
            new['auto_check'] = True
        elif 'auto_check' in patch and not bool(patch.get('auto_check')):
            new['auto_check'] = False
            new['auto_install'] = False
        elif new['auto_install']:
            new['auto_check'] = True
        # A cached release result is only valid for the exact discovery/trust policy
        # that produced it. An earlier version only invalidated on repo changes, so switching stable
        # -> prerelease, changing the asset pattern or pinning a signing key could show
        # a stale candidate for up to six hours.
        if any(new.get(k) != cfg.get(k) for k in DISCOVERY_KEYS):
            new.pop('last_result', None); new.pop('last_check', None)
        _atomic_json(self.config_path, {k: v for k, v in new.items() if k in DEFAULTS or k in KEPT_KEYS})
        return {'ok': True, **self.public_config()}

    # ----------------------------------------------------------------- network
    def _api_releases_url(self, cfg):
        owner_repo = cfg['repo']
        if cfg['provider'] == 'github':
            return f'https://api.github.com/repos/{owner_repo}/releases?per_page=30'
        return f"{cfg['base_url']}/api/v1/repos/{owner_repo}/releases?limit=30"

    @staticmethod
    def _headers(cfg):
        h = {'User-Agent': 'GameDeck-updater', 'Accept': 'application/json'}
        if cfg.get('provider') == 'github':
            h['Accept'] = 'application/vnd.github+json'
        return h

    @staticmethod
    def _fetch_json(url, headers):
        from gamedeck.core.secure_fetch import fetch_json  # lazy: updater bootstrap stays import-safe
        doc, _meta = fetch_json(url, headers=headers, timeout=20, max_bytes=8 * 1024 * 1024)
        return doc

    @staticmethod
    def _fetch_bytes(url, headers, max_bytes):
        from gamedeck.core.secure_fetch import fetch_bytes
        data, _meta = fetch_bytes(url, headers=headers, timeout=30, max_bytes=max_bytes)
        return data

    @staticmethod
    def _download(url, target, headers, progress):
        from gamedeck.core.secure_fetch import download_https
        return download_https(url, target, headers=headers, timeout=60, max_bytes=MAX_ASSET, progress=progress)

    def _asset_match(self, name, cfg):
        import fnmatch
        return fnmatch.fnmatchcase(name, cfg['asset_pattern']) and name.lower().endswith('.zip')

    @staticmethod
    def _asset_url(asset):
        url = str(asset.get('browser_download_url') or '')
        return url if url.startswith('https://') else ''

    @staticmethod
    def _asset_rank(asset, version):
        """Prefer the installable package over similarly named source/debug archives.

        A repository can publish multiple ``GameDeck*.zip`` assets. An earlier version picked the
        alphabetically first one, which could be a source archive and then fail only
        after download. Keep custom ``asset_pattern`` support, but make the canonical
        runtime package deterministic when several files match.
        """
        name = str(asset.get('name') or '')
        low = name.lower()
        canonical = {f'gamedeck-{version}.zip', f'gamedeck-v{version}.zip'}
        if low in canonical:
            return (0, len(name), low)
        noisy = any(tok in low for tok in ('-source', '_source', '.source', '-src', '_src', '-debug', '-symbols'))
        return (2 if noisy else 1, len(name), low)

    def _pick(self, releases, cfg):
        best = None
        for rel in releases if isinstance(releases, list) else []:
            if not isinstance(rel, dict) or rel.get('draft'):
                continue
            tag = str(rel.get('tag_name') or '')
            key = semver_key(tag)
            if key is None:
                continue
            # "stable" means a final semantic version, even if a maintainer forgot
            # to tick the provider's prerelease flag on an rc/beta release.
            if cfg['channel'] != 'prerelease' and (rel.get('prerelease') or key[3] != 9):
                continue
            version = tag.lstrip('vV')
            assets = [a for a in rel.get('assets') or [] if isinstance(a, dict)]
            zips = [a for a in assets if self._asset_match(str(a.get('name') or ''), cfg) and self._asset_url(a)]
            if not zips:
                continue
            asset = sorted(zips, key=lambda a: self._asset_rank(a, version))[0]
            names = {str(a.get('name') or ''): a for a in assets}
            companions = {k: self._asset_url(v) for k, v in names.items()
                          if k in (f"{asset['name']}.sha256", f"{asset['name']}.sig", 'SHA256SUMS') and self._asset_url(v)}
            if cfg.get('public_key'):
                integrity = 'signature' if f"{asset['name']}.sig" in companions else 'none'
            else:
                has_digest = bool(re.fullmatch(r'sha256:[0-9a-fA-F]{64}', str(asset.get('digest') or '')))
                integrity = 'sha256' if (has_digest or f"{asset['name']}.sha256" in companions or 'SHA256SUMS' in companions) else 'none'
            row = {
                'tag': tag, 'version': version, 'name': str(rel.get('name') or tag)[:200],
                'notes': str(rel.get('body') or '')[:4000], 'published_at': str(rel.get('published_at') or ''),
                'prerelease': bool(rel.get('prerelease')), 'integrity': integrity,
                'asset': {'name': str(asset.get('name')), 'size': int(asset.get('size') or 0), 'url': self._asset_url(asset),
                          'digest': str(asset.get('digest') or '')},
                'companions': companions,
            }
            if best is None or semver_key(tag) > semver_key(best['tag']):
                best = row
        return best

    def check(self, force=False):
        for _ in range(3):
            answer = self._check_once(force)
            if answer is not None:
                return answer
            force = True   # The repository, the channel or the key changed while the releases were read: asked again
        return {'ok': False, 'error': _tr('Réglages modifiés pendant la vérification : vérifier à nouveau', 'Settings changed during the check: check again'), 'current': self.current}

    def _left_out(self, releases, cfg):
        """The pre-versions of a list of releases the stable channel does not show, though they could be installed."""
        out = []
        for rel in releases if isinstance(releases, list) else []:
            row = self._pick([rel], {**cfg, 'channel': 'prerelease'})
            if row and (row['prerelease'] or semver_key(row['tag'])[3] != 9):
                out.append(row['version'])
        return out[:30]

    def _check_once(self, force):
        cfg = self.config()
        if not cfg.get('repo'):
            return {'ok': False, 'error': _tr('Dépôt de mise à jour non configuré', 'Update repository not set'), 'current': self.current}
        last = cfg.get('last_result') if isinstance(cfg.get('last_result'), dict) else None
        rejected_last=last and isinstance(last.get('latest'),dict) and self.is_rejected(last['latest'].get('version') or last['latest'].get('tag') or '')
        if not force and last and not rejected_last and time.time() - float(cfg.get('last_check') or 0) < CHECK_INTERVAL:
            return self._with_current({**last, 'cached': True})
        try:
            releases = self._fetch_json(self._api_releases_url(cfg), self._headers(cfg))
        except Exception as e:
            return {'ok': False, 'error': _tr('Dépôt injoignable : ', 'Repository unreachable: ') + _redact_text(e), 'current': self.current}
        best = self._pick(releases, cfg)
        result = {'ok': True, 'latest': best}
        if cfg['channel'] != 'prerelease':
            result['prereleases'] = self._left_out(releases, cfg)
        try:
            with self._config_lock:
                # As the configuration is now: up to twenty seconds went by, a setting may have changed.
                now = self.config(strict=True)
                if any(now.get(k) != cfg.get(k) for k in DISCOVERY_KEYS):
                    return None
                now['last_check'] = int(time.time()); now['last_result'] = result
                _atomic_json(self.config_path, now)
        except OSError as e:
            self.log('warning', 'vérification des mises à jour non enregistrée : ' + _redact_text(e))
        return self._with_current(result)

    def _with_current(self, result):
        best = result.get('latest')
        return {**result, 'current': self.current,
                'prereleases_newer': sum(1 for v in result.get('prereleases') or [] if is_newer(v, self.current)),
                'update_available': bool(best and is_newer(best['version'], self.current))}

    # ---------------------------------------------------------------- download
    def _expected_sha256(self, release, cfg):
        digest = release['asset'].get('digest') or ''
        if digest.startswith('sha256:') and re.fullmatch(r'[0-9a-f]{64}', digest[7:].lower()):
            return digest[7:].lower()
        comp = release.get('companions') or {}
        name = release['asset']['name']
        for key in (f'{name}.sha256', 'SHA256SUMS'):
            url = comp.get(key)
            if not url:
                continue
            text = self._fetch_bytes(url, self._headers(cfg), 256 * 1024).decode('utf-8', 'replace')
            for line in text.splitlines():
                raw = line.strip()
                parts = raw.split()
                if not parts:
                    continue
                # GNU/coreutils format: <sha256> [*]filename. A dedicated
                # <archive>.sha256 is also allowed to contain only the digest; a
                # multi-file SHA256SUMS must name the matching archive explicitly.
                if re.fullmatch(r'[0-9a-fA-F]{64}', parts[0]):
                    if key != 'SHA256SUMS' and len(parts) == 1:
                        return parts[0].lower()
                    if len(parts) >= 2 and parts[-1].lstrip('*').split('/')[-1] == name:
                        return parts[0].lower()
                # BSD format: SHA256 (file.zip) = <digest>
                m = re.fullmatch(r'SHA256 \((.+)\) = ([0-9a-fA-F]{64})', raw, flags=re.IGNORECASE)
                if m and Path(m.group(1)).name == name:
                    return m.group(2).lower()
        return ''

    def _verify_signature(self, zip_path, release, cfg):
        url = (release.get('companions') or {}).get(f"{release['asset']['name']}.sig")
        if not url:
            raise UpdateError(_tr('Signature manquante : cette configuration exige <archive>.sig', 'Signature missing: this configuration requires <archive>.sig'))
        raw = self._fetch_bytes(url, self._headers(cfg), 4096).strip()
        sig = None
        text = raw.decode('ascii', 'ignore').strip()
        if re.fullmatch(r'[0-9a-fA-F]{128}', text):
            sig = bytes.fromhex(text)
        elif len(raw) == 64:
            sig = raw
        else:
            import base64
            try:
                sig = base64.b64decode(text, validate=True)
            except Exception:
                sig = None
        if not sig or len(sig) != 64:
            raise UpdateError(_tr('Signature illisible', 'Unreadable signature'))
        from gamedeck.core.ed25519_verify import verify_file
        if not verify_file(bytes.fromhex(cfg['public_key']), zip_path, sig):
            raise UpdateError(_tr('Signature Ed25519 invalide : archive refusée', 'Invalid Ed25519 signature: archive refused'))

    def _inspect(self, zip_path, expected_version):
        with zipfile.ZipFile(zip_path) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ENTRIES:
                raise UpdateError(_tr('Archive : trop de fichiers', 'Archive: too many files'))
            if sum(max(0, i.file_size) for i in infos) > MAX_UNPACKED:
                raise UpdateError(_tr('Archive : taille décompressée excessive', 'Archive: unpacked size too large'))
            names = set()
            info_by_name = {}
            for info in infos:
                name = info.filename.replace('\\', '/')
                mode = (info.external_attr >> 16) & 0o170000
                if '\x00' in name or len(name) > 1024:
                    raise UpdateError(_tr('Archive : nom de fichier invalide', 'Archive: invalid file name'))
                if name.startswith('/') or '..' in name.split('/') or re.match(r'^[A-Za-z]:', name):
                    raise UpdateError(_tr(f'Entrée refusée : {name}', f'Entry refused: {name}'))
                bare = name[:-1] if name.endswith('/') else name
                normalized = posixpath.normpath(bare)
                if not bare or normalized != bare or normalized in {'.', '..'}:
                    raise UpdateError(_tr(f'Archive : chemin ambigu refusé : {name}', f'Archive: ambiguous path refused: {name}'))
                if mode and mode not in (0o100000, 0o040000):
                    raise UpdateError(_tr(f'Lien ou fichier spécial refusé : {name}', f'Link or special file refused: {name}'))
                if info.flag_bits & 0x1:
                    raise UpdateError(_tr('Archive chiffrée refusée', 'Encrypted archive refused'))
                if not (name == 'GameDeck/' or name.startswith('GameDeck/')):
                    raise UpdateError(_tr('Archive inattendue : dossier racine GameDeck/ requis', 'Unexpected archive: root folder GameDeck/ required'))
                # Reject duplicate/ambiguous normalized paths before extractall can
                # overwrite one entry with another. Case-folding also protects future
                # case-insensitive targets without changing Linux behaviour.
                folded = name.casefold()
                if folded in names:
                    raise UpdateError(_tr(f'Archive : chemin dupliqué ou ambigu : {name}', f'Archive: duplicate or ambiguous path: {name}'))
                names.add(folded)
                info_by_name[name] = info
            for req in REQUIRED_ENTRIES:
                full = f'GameDeck/{req}'
                info = info_by_name.get(full)
                if info is None:
                    raise UpdateError(_tr(f'Archive incomplète : {req} manquant', f'Incomplete archive: {req} missing'))
                if info.is_dir():
                    raise UpdateError(_tr(f'Archive invalide : {req} doit être un fichier', f'Invalid archive: {req} must be a file'))
            try:
                plugin_info = info_by_name['GameDeck/plugin.json']
                if int(plugin_info.file_size or 0) > 1024 * 1024:
                    raise UpdateError(_tr('plugin.json anormalement volumineux', 'plugin.json abnormally large'))
                meta = json.loads(zf.read(plugin_info).decode('utf-8'))
            except (KeyError, ValueError, UnicodeError) as e:
                raise UpdateError(_tr(f'plugin.json illisible : {e}', f'plugin.json unreadable: {e}'))
            if meta.get('name') != 'GameDeck':
                raise UpdateError(_tr('Ce paquet n’est pas GameDeck', 'This package is not GameDeck'))
            if semver_key(meta.get('version')) != semver_key(expected_version):
                raise UpdateError(_tr(f"Version du paquet ({meta.get('version')}) différente de la version publiée ({expected_version})", f"Version of the package ({meta.get('version')}) differs from the published one ({expected_version})"))
            return meta

    def _set(self, **kw):
        with self._lock:
            self._state.update(kw)

    def state(self):
        with self._lock:
            return dict(self._state)

    def writable_report(self):
        """Explain whether the live plugin tree can be updated in-place.

        This is deliberately read-only because the status RPC is polled by the UI.
        It exposes the blocker instead of letting the Install button silently do
        nothing when Decky did not start the plugin with the expected permissions.
        """
        try:
            root_ok = os.access(self.root, os.W_OK | os.X_OK)
            work_ok = (not self.work.exists()) or os.access(self.work, os.W_OK | os.X_OK)
            blocked = [e for e in RUNTIME_ENTRIES if (self.root / e).exists() and not os.access(self.root / e, os.W_OK)]
            ok = bool(root_ok and work_ok and not blocked)
            if ok:
                reason = ''
            elif not root_ok:
                reason = _tr(f'Dossier GameDeck non modifiable par le backend (euid={os.geteuid()})', f'GameDeck folder not writable by the backend (euid={os.geteuid()})')
            elif not work_ok:
                reason = _tr(f'Dossier de travail .gd-update non modifiable (euid={os.geteuid()})', f'Working folder .gd-update not writable (euid={os.geteuid()})')
            else:
                reason = _tr('Entrées runtime non modifiables : ', 'Plugin files not writable: ') + ', '.join(blocked[:8])
            return {'ok': ok, 'reason': reason, 'euid': int(os.geteuid()), 'blocked_entries': blocked[:16]}
        except OSError as exc:
            return {'ok': False, 'reason': _tr(f'Permissions updater illisibles ({type(exc).__name__})', f'Update permissions unreadable ({type(exc).__name__})'), 'euid': int(os.geteuid()), 'blocked_entries': []}

    def writable(self):
        return bool(self.writable_report().get('ok'))

    def install(self, tag=''):
        """Download, verify, stage and apply the release ``tag`` (or the latest one)."""
        with self._lock:
            if self._state.get('phase') in ('checking', 'downloading', 'verifying', 'applying'):
                return {'ok': False, 'busy': True, 'error': _tr('Mise à jour déjà en cours', 'Update already in progress')}
            self._state = {'phase': 'checking', 'progress': 0, 'message': _tr('Vérification de la version…', 'Checking the version…'), 'error': ''}
        try:
            if not self.writable():
                raise UpdateError(_tr('Dossier du plugin non modifiable par GameDeck (installé par Decky en root) : mettre à jour avec « sudo bash scripts/install.sh » ou depuis Decky',
                                      'Plugin folder not writable by GameDeck (installed by Decky as root): update with “sudo bash scripts/install.sh” or from Decky'))
            info = self.check(force=True)
            cfg = self.config()   # Read after the check: a signing key set meanwhile is required
            if not info.get('ok'):
                raise UpdateError(info.get('error') or _tr('Vérification impossible', 'Check failed'))
            release = info.get('latest')
            if not release or (tag and release['tag'] != tag):
                raise UpdateError(_tr('Version introuvable ou plus la dernière : vérifier à nouveau', 'Version not found, or no longer the latest: check again'))
            if not is_newer(release['version'], self.current):
                raise UpdateError(_tr(f"Déjà à jour ({self.current})", f'Already up to date ({self.current})'))
            if release['integrity'] == 'none':
                raise UpdateError(_tr('Signature Ed25519 requise (clé publique configurée) mais absente de la version publiée : installation refusée', 'Ed25519 signature required (public key set) but missing from the published version: install refused')
                                  if cfg.get('public_key') else
                                  _tr('Cette version ne publie ni signature ni empreinte SHA-256 : installation refusée', 'This version publishes neither a signature nor a SHA-256 checksum: install refused'))
            staging_root = self.work / 'download'
            shutil.rmtree(staging_root, ignore_errors=True)
            staging_root.mkdir(parents=True)
            zip_path = staging_root / 'GameDeck.zip'
            self._set(phase='downloading', message=_tr(f"Téléchargement de {release['version']}…", f"Downloading {release['version']}…"), progress=0)
            total = max(1, int(release['asset'].get('size') or 0))
            self._download(release['asset']['url'], zip_path, {'User-Agent': 'GameDeck-updater'},
                           lambda n, *_: self._set(progress=min(99, int(n * 100 / total))))
            self._set(phase='verifying', message=_tr('Vérification de l’archive…', 'Verifying the archive…'), progress=100)
            h = hashlib.sha256()
            with open(zip_path, 'rb') as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b''):
                    h.update(chunk)
            actual = h.hexdigest()
            if cfg.get('public_key'):
                self._verify_signature(zip_path, release, cfg)
            else:
                expected = self._expected_sha256(release, cfg)
                if not expected:
                    raise UpdateError(_tr('Empreinte SHA-256 introuvable pour cette archive', 'SHA-256 checksum not found for this archive'))
                if expected != actual:
                    raise UpdateError(_tr('Empreinte SHA-256 différente : téléchargement corrompu ou modifié', 'Different SHA-256 checksum: download corrupt or altered'))
            meta = self._inspect(zip_path, release['version'])
            unpack = staging_root / 'unpacked'
            with zipfile.ZipFile(zip_path) as zf:
                zf.extractall(unpack)
            self._ensure_running()
            # Re-evaluate the runtime state at the transaction boundary.  A game or
            # transfer may have started while the release was downloading/verifying;
            # never mutate the live Decky plugin tree in that window.
            self._ensure_apply_safe()
            self._set(phase='applying', message=_tr('Installation…', 'Installing…'))
            self._apply(unpack / 'GameDeck', meta.get('version'), actual)
            shutil.rmtree(staging_root, ignore_errors=True)
            self._set(phase='installed', message=_tr(f"Version {meta.get('version')} installée · redémarrer pour l’activer", f"Version {meta.get('version')} installed · restart to turn it on"), progress=100)
            self.log('info', f"mise à jour du plugin {self.current} → {meta.get('version')} installée (sha256 {actual[:12]}…)")
            return {'ok': True, 'installed': meta.get('version'), 'restart_required': True, 'sha256': actual}
        except UpdateDeferred as e:
            err = _redact_text(e)
            self._set(phase='deferred', error='', message=err, progress=100)
            self.log('info', err)
            shutil.rmtree(self.work / 'download', ignore_errors=True)
            return {'ok': False, 'deferred': True, 'error': err}
        except Exception as e:
            err=_redact_text(e)
            self._set(phase='error', error=err, message='')
            self.log('error', f'mise à jour du plugin : {err}')
            shutil.rmtree(self.work / 'download', ignore_errors=True)
            return {'ok': False, 'error': err}

    # ------------------------------------------------------------------- apply
    @property
    def journal_path(self):
        return self.work / 'journal.json'

    @property
    def pending_path(self):
        return self.work / 'pending.json'

    def backups(self):
        d = self.work / 'backup'
        rows = []
        for p in sorted(d.iterdir()) if d.is_dir() else []:
            meta = _load_json(p / 'plugin.json', {})
            if p.is_dir() and meta.get('name') == 'GameDeck':
                rows.append({'version': str(meta.get('version') or p.name), 'path': str(p)})
        return rows

    def _swap(self, source_dir, backup_dir, new_version, reason):
        """Move live entries to ``backup_dir`` and ``source_dir`` entries live, journaled."""
        source_dir, backup_dir = Path(source_dir), Path(backup_dir)
        backup_dir.mkdir(parents=True, exist_ok=True)
        journal = {'phase': 'applying', 'reason': reason, 'backup': str(backup_dir), 'source': str(source_dir),
                   'new_version': new_version, 'steps': []}
        _atomic_json(self.journal_path, journal)
        try:
            for entry in RUNTIME_ENTRIES:
                self._ensure_running()
                live, new, old = self.root / entry, source_dir / entry, backup_dir / entry
                if not new.exists() and entry not in ('main.py', 'plugin.json', 'dist', 'gamedeck'):
                    continue  # optional file absent from the incoming tree: keep the live one
                if live.exists() or live.is_symlink():
                    journal['steps'].append({'entry': entry, 'op': 'backup'}); _atomic_json(self.journal_path, journal)
                    os.replace(live, old)
                if new.exists():
                    journal['steps'].append({'entry': entry, 'op': 'install'}); _atomic_json(self.journal_path, journal)
                    os.replace(new, live)
            journal['phase'] = 'done'; _atomic_json(self.journal_path, journal)
        except BaseException:
            self._undo(journal)
            raise
        try:
            self.journal_path.unlink()
        except OSError:
            pass

    def _undo(self, journal):
        backup = Path(journal['backup']); source = Path(journal['source']); errors=[]
        for step in reversed(journal.get('steps') or []):
            entry = step['entry']; live = self.root / entry
            try:
                if step['op'] == 'install' and live.exists():
                    os.replace(live, source / entry)
                elif step['op'] == 'backup' and (backup / entry).exists():
                    if live.exists():
                        shutil.rmtree(live) if live.is_dir() and not live.is_symlink() else live.unlink()
                    os.replace(backup / entry, live)
            except OSError as e:
                msg = _redact_text(e); errors.append(f'{entry}: {msg}'); self.log('error', f'annulation mise à jour ({entry}) : {msg}')
        if errors:
            journal['rollback_errors']=errors[-20:]; _atomic_json(self.journal_path,journal); return False
        try:
            self.journal_path.unlink()
        except OSError:
            pass
        return True

    def _apply(self, source_dir, new_version, sha256):
        with self._lock:
            # Keep only the version being replaced as rollback target.
            shutil.rmtree(self.work / 'backup', ignore_errors=True)
            backup = self.work / 'backup' / re.sub(r'[^A-Za-z0-9_.-]', '_', self.current)
            self._swap(source_dir, backup, new_version, 'update')
            for cache in self.root.rglob('__pycache__'):
                shutil.rmtree(cache, ignore_errors=True)
            _atomic_json(self.pending_path, {'version': new_version, 'previous': self.current, 'backup': str(backup),
                                             'sha256': sha256, 'installed_at': int(time.time())})

    def rollback(self, reason='manuel'):
        """Put the previous version back (the current one becomes the backup)."""
        with self._lock:
            rows = self.backups()
            if not rows:
                return {'ok': False, 'error': _tr('Aucune version précédente conservée', 'No previous version kept')}
            prev = Path(rows[-1]['path'])
            live_meta = _load_json(self.root / 'plugin.json', {})
            hold = self.work / 'rollback-hold'
            shutil.rmtree(hold, ignore_errors=True)
            try:
                self._swap(prev, hold, rows[-1]['version'], f'rollback:{reason}')
            except Exception as e:
                return {'ok': False, 'error': _tr('Retour arrière impossible : ', 'Going back failed: ') + _redact_text(e)}
            shutil.rmtree(prev, ignore_errors=True)
            # The version we just left becomes the rollback target.
            dest = self.work / 'backup' / re.sub(r'[^A-Za-z0-9_.-]', '_', str(live_meta.get('version') or 'previous'))
            shutil.rmtree(self.work / 'backup', ignore_errors=True)
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.replace(hold, dest)
            try:
                self.pending_path.unlink()
            except OSError:
                pass
            for cache in self.root.rglob('__pycache__'):
                shutil.rmtree(cache, ignore_errors=True)
            self.log('warning', f"plugin revenu à la version {rows[-1]['version']} ({reason})")
            return {'ok': True, 'restored': rows[-1]['version'], 'restart_required': True}

    # --------------------------------------------------------------- lifecycle
    def recover_interrupted(self):
        """Called at startup: undo a swap interrupted by a crash/power loss."""
        journal = _load_json(self.journal_path, {})
        if journal.get('phase') == 'applying':
            if not self._undo(journal):
                raise UpdateError(_tr('Mise à jour interrompue : restauration précédente incomplète, journal conservé', 'Update interrupted: earlier restore incomplete, journal kept'))
            self.log('warning', 'mise à jour du plugin interrompue : fichiers précédents restaurés')
            return True
        return False

    def pending(self):
        return _load_json(self.pending_path, {})

    # ------------------------------------------------ releases that failed to boot
    def rejected(self):
        with self._config_lock:
            return self._rejected()

    def _rejected(self):
        cfg = _load_json(self.config_path, {})
        r = cfg.get('rejected') if isinstance(cfg.get('rejected'), dict) else {}
        changed = False; clean = {}
        for version, row in r.items():
            if not isinstance(row, dict):
                continue
            item = dict(row)
            red = _redact_text(item.get('error') or '')
            if red != item.get('error'):
                item['error'] = red; changed = True
            clean[str(version)] = item
        if changed:
            cfg['rejected'] = clean
            _atomic_json(self.config_path, cfg)
        return clean

    def is_rejected(self, version):
        key = semver_key(version)
        return key is not None and any(semver_key(v) == key for v in self.rejected())

    def _set_rejected(self, version, reason=None):
        """Remember (reason given) or forget (reason None) a release that could not start.
        Without this, auto-install reinstalled the same broken release after every
        automatic rollback — an endless install → Decky reload → rollback → reload cycle."""
        with self._config_lock:
            self._note_rejected(_load_json(self.config_path, {}, strict=True), version, reason)

    def _note_rejected(self, cfg, version, reason):
        rej = cfg.get('rejected') if isinstance(cfg.get('rejected'), dict) else {}
        rej = {v: d for v, d in rej.items() if semver_key(v) != semver_key(version)}
        if reason is not None:
            rej[str(version)] = {'at': int(time.time()), 'error': _redact_text(reason)[:300]}
        cfg['rejected'] = dict(list(rej.items())[-10:])
        last=cfg.get('last_result');latest=last.get('latest') if isinstance(last,dict) else None
        if reason is not None and isinstance(latest,dict) and semver_key(latest.get('version') or latest.get('tag'))==semver_key(version):
            cfg.pop('last_result',None);cfg['last_check']=0
        _atomic_json(self.config_path, cfg)

    def mark_started(self):
        """The running backend started fine: a pending update of this version is verified."""
        if self.is_rejected(self.current):
            self._set_rejected(self.current, None)  # a manual reinstall that works clears it
        p = self.pending()
        if p and semver_key(p.get('version')) == semver_key(self.current):
            try:
                self.pending_path.unlink()
            except OSError:
                pass
            self.log('info', f'mise à jour {self.current} vérifiée au démarrage')
            return True
        live = _load_json(self.root / 'plugin.json', {}).get('version')
        if p and semver_key(p.get('version')) != semver_key(live):
            # The live files are no longer the pending release (manual reinstall keeps
            # .gd-update/): a stale marker would make the loop reload Decky forever.
            try:
                self.pending_path.unlink()
            except OSError:
                pass
            self.log('warning', f"mise à jour en attente {p.get('version')} obsolète (fichiers actuels : {live}) : ignorée")
        return False

    def boot_failed(self, error=''):
        """The backend could not be built. If this is a freshly installed update, restore
        the previous version automatically (effective at the next restart)."""
        p = self.pending()
        if p and semver_key(p.get('version')) == semver_key(self.current) and self.backups():
            r = self.rollback(reason=f'démarrage impossible : {str(error)[:200]}')
            if r.get('ok'):
                try:
                    self._set_rejected(self.current, error or 'démarrage impossible')
                except OSError as e:   # The files are restored: the reload that takes them must still be asked
                    self.log('warning', 'version en échec non notée : ' + _redact_text(e))
            return {**r, 'auto': True}
        return {'ok': False, 'auto': False}

    def status(self):
        cfg = self.public_config()
        last = cfg.get('last_result') if isinstance(cfg.get('last_result'), dict) else None
        wr = self.writable_report()
        out = {'ok': True, 'current': self.current, 'config': {k: cfg[k] for k in DEFAULTS if k in cfg},
               'configured': cfg['configured'], 'signed': cfg['signed'], 'last_check': cfg.get('last_check') or 0,
               'next_check': (int(cfg.get('last_check') or 0) + CHECK_INTERVAL) if cfg.get('last_check') else 0,
               'check_interval': CHECK_INTERVAL,
               'state': self.state(), 'backups': self.backups(), 'pending': self.pending(), 'writable': wr['ok'],
               'writable_reason': wr['reason'], 'writable_detail': wr,
               'privileged': os.geteuid() == 0, 'rejected': self.rejected()}
        if last:
            out.update(self._with_current(last))
        return out


# ----------------------------------------------------------------- a version that cannot be imported
def schedule_decky_reload(delay=4):
    """Restart Decky once this call has answered — ``PluginRuntimeMixin._schedule_decky_reload`` without the package."""
    if os.geteuid() != 0 or not shutil.which('systemctl'):
        return {'ok': False, 'error': _tr('Rechargement automatique des plugins indisponible : redémarrer Steam', 'Automatic plugin reload unavailable: restart Steam')}
    import subprocess
    env = dict(os.environ); env.pop('LD_PRELOAD', None)
    env.pop('LD_LIBRARY_PATH', None)   # Decky's own libraries, not the system's
    if env.get('LD_LIBRARY_PATH_ORIG'):
        env['LD_LIBRARY_PATH'] = env['LD_LIBRARY_PATH_ORIG']
    restart = [shutil.which('systemctl'), 'restart', 'plugin_loader.service']
    error = ''
    for command in ([shutil.which('systemd-run') or '', '--quiet', '--collect', f'--on-active={int(delay)}s', *restart],
                    [restart[0], '--no-block', *restart[1:]]):
        if not command[0]:
            continue
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=10, env=env)
        except (OSError, subprocess.SubprocessError) as exc:
            error = type(exc).__name__
            continue
        if done.returncode == 0:
            return {'ok': True, 'scheduled': True, 'delay': int(delay), 'scope': 'decky'}
        error = _redact_text(done.stderr or done.stdout or '').strip()[-300:]
    return {'ok': False, 'error': error}


def recovery_plugin(decky, root, version, error, trace):
    """The class Decky gets when the ``gamedeck`` package cannot be imported: it puts the previous version back when this
    one has just been installed, and otherwise keeps the diagnostic and the updates page answering. Standard library only."""
    import asyncio
    error = _redact_text(error)

    class Plugin:
        def __init__(self):
            self.app, self.updater, self._update_boot = None, None, {}
            self._bootstrap = {'version': version, 'ready': False, 'stage': 'import-error', 'error': error,
                               'traceback': _redact_text(trace)[-6000:]}

        def __getattr__(self, name):   # What needs the package is refused in one sentence, not « no attribute »
            if name.startswith('_'):
                raise AttributeError(name)

            async def refused(*_args, **_kwargs):
                raise RuntimeError(f'Backend GameDeck indisponible (import-error) : {error}')
            return refused

        def _log(self, level, message):
            try:
                getattr(decky.logger, 'info' if level == 'info' else 'warning')(f'[GameDeck update] {_redact_text(message)}')
            except Exception:
                pass

        def _restore(self):
            self.updater = PluginUpdater(root, decky.DECKY_PLUGIN_SETTINGS_DIR, version, self._log)
            if self.updater.recover_interrupted():   # Cut in the middle: the files are whole again, and only wait to be loaded
                result = {'ok': True, 'auto': True, 'restored': str(_load_json(Path(root) / 'plugin.json', {}).get('version') or '')}
            else:
                result = self.updater.boot_failed(error)
            if result.get('auto'):
                self._update_boot = result
            if result.get('ok'):
                self._bootstrap['error'] = error + ' · ' + _tr(f"mise à jour annulée automatiquement : version {result.get('restored')} restaurée, rechargement des plugins programmé",
                                                              f"update cancelled automatically: version {result.get('restored')} restored, plugin reload scheduled")
                reload = schedule_decky_reload()
                if not reload.get('ok'):
                    self._log('warning', f"rechargement après retour arrière : {reload.get('error') or 'échec'}")

        async def _main(self):
            self._log('warning', f'GameDeck {version} : {error}')
            try:
                await asyncio.to_thread(self._restore)
            except Exception as exc:
                self._update_boot = {'ok': False, 'error': _redact_text(f'{type(exc).__name__}: {exc}')}
                self._log('warning', f"retour arrière : {self._update_boot['error']}")

        async def _unload(self):
            if self.updater is not None:
                self.updater.request_stop()

        async def get_status(self):
            return {'version': version, 'backend_ready': False, 'backend_stage': 'import-error', 'backend_error': self._bootstrap['error']}

        async def get_backend_diagnostic(self):
            return {**self._bootstrap, 'ok': True, 'backend_version': version, 'app_constructed': False,
                    'plugin_json_version': str(_load_json(Path(root) / 'plugin.json', {}).get('version') or '')}

        async def _ask(self, name, *args):
            if self.updater is None:
                return {'ok': False, 'error': _tr('Module de mise à jour indisponible', 'Update module unavailable')}
            return await asyncio.to_thread(getattr(self.updater, name), *args)

        async def get_plugin_update_status(self):
            return {**await self._ask('status'), 'boot': self._update_boot}

        async def get_plugin_update_progress(self):
            return self.updater.state() if self.updater else {'phase': 'unavailable'}

        async def configure_plugin_update(self, config=None):
            return await self._ask('configure', config or {})

        async def check_plugin_update(self, force=True):
            return await self._ask('check', bool(force))

        async def install_plugin_update(self, tag=''):
            return await self._then_reload(await self._ask('install', str(tag or '')))

        async def rollback_plugin_update(self):
            return await self._then_reload(await self._ask('rollback', 'manuel'))

        async def _then_reload(self, result):
            if result.get('ok') and self.updater.config().get('auto_restart') is not False:
                result['decky_reload'] = await asyncio.to_thread(schedule_decky_reload)
            return result

        async def reload_decky_loader(self):
            return await asyncio.to_thread(schedule_decky_reload, 3)

    return Plugin
