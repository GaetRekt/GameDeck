import os
from pathlib import Path
from .redaction import redact_text
from .i18n import tr


def run_target_checks(self):
    uid = self._uid()
    rows = self._processes(uid)
    checks = []

    steam_bin = self._find_executable('steam')
    checks.append(self._check('steam-binary', tr('Steam installé', 'Steam installed'), bool(steam_bin), steam_bin or tr('steam introuvable', 'steam not found')))
    steam_proc = self._has_process(rows, 'steamwebhelper', '/steam ', '/steam -', ' steam ') or self._has_process(rows, 'steam')
    checks.append(self._check('steam-process', tr('Steam actif', 'Steam running'), bool(steam_proc), f'PID {steam_proc[0]}' if steam_proc else tr('processus Steam non détecté', 'Steam process not found')))

    # GameDeck runs as a privileged Decky plugin, so plugin_loader itself
    # can be root even though Steam/gamescope belong to the Decky user.
    decky_proc = self._has_process(self._processes(None), 'plugin_loader', 'pluginloader', 'decky')
    checks.append(self._check('decky-process', tr('Decky / plugin loader actif', 'Decky / plugin loader running'), bool(decky_proc), f'PID {decky_proc[0]}' if decky_proc else tr('processus Decky non détecté', 'Decky process not found')))

    gamescope_proc = self._has_process(rows, 'gamescope')
    checks.append(self._check('gamescope-process', tr('Gamescope actif', 'Gamescope running'), bool(gamescope_proc), f'PID {gamescope_proc[0]}' if gamescope_proc else tr('gamescope non détecté', 'gamescope not found'), severity='warn'))

    try:
        env = self.app.launcher._steam_env(uid)
    except Exception as e:
        env = {}
        checks.append(self._check('steam-session', tr('Session graphique Steam', 'Steam graphical session'), False, redact_text(e)))
    else:
        display = env.get('WAYLAND_DISPLAY') or env.get('DISPLAY') or ''
        checks.append(self._check('steam-session', tr('Session graphique Steam', 'Steam graphical session'), bool(display), display or 'DISPLAY/WAYLAND_DISPLAY absent'))
        runtime = env.get('XDG_RUNTIME_DIR') or ''
        checks.append(self._check('xdg-runtime', 'XDG_RUNTIME_DIR', bool(runtime and Path(runtime).is_dir()), runtime or tr('absent', 'missing'), severity='warn'))

    settings = self.app.settings.get()
    try:
        sa = self.app.settings.audit()
    except Exception as exc:
        sa = {'ok': False, 'checked': 0, 'issues': [redact_text(exc)], 'unknown': []}
    setting_detail = tr(f"{int(sa.get('checked') or 0)} réglages normalisés", f"{int(sa.get('checked') or 0)} settings normalised")
    if sa.get('issues'):
        setting_detail += ' · ' + ' ; '.join(map(str, sa.get('issues')[:4]))
    if sa.get('unknown'):
        setting_detail += tr(f" · {len(sa.get('unknown') or [])} ancien(s) réglage(s) ignoré(s)", f" · {len(sa.get('unknown') or [])} old setting(s) ignored")
    checks.append(self._check('settings-schema', tr('Paramètres du Catalogue', 'The Catalog settings'), bool(sa.get('ok')), setting_detail,
                              severity='warn', audit=sa))
    root = Path(str(settings.get('install_root') or (self.home / 'Games'))).expanduser()
    parent = root if root.exists() else root.parent
    writable = parent.is_dir() and (self.app.storage._writable(parent) if hasattr(self.app, 'storage') else os.access(parent, os.W_OK))
    checks.append(self._check('install-root', tr('Stockage jeux accessible pour l’utilisateur Decky', 'Game storage reachable for the Decky user'), writable, str(root)))

    compat = self.app.compat.discover()
    default = self.app.compat.default()
    checks.append(self._check('proton', tr('Proton détecté', 'Proton found'), bool(default), tr(f'{len(compat)} outil(s) · {default.get("name") if default else "aucun"}', f'{len(compat)} tool(s) · {default.get("name") if default else "none"}'), severity='warn', count=len(compat)))

    umu = self._find_executable('umu-run')
    if umu:
        ok, out, rc = self._run([umu, '--version'])
        # Some umu builds return a non-zero status for --version while still proving
        # that the executable is runnable; execution errors are what matter here.
        runnable = rc is not None
        checks.append(self._check('umu', 'UMU runnable', runnable, (out.splitlines()[:1] or [umu])[0], severity='warn', path=umu))
    else:
        checks.append(self._check('umu', tr('UMU disponible', 'UMU available'), False, tr('umu-run absent (optionnel)', 'umu-run missing (optional)'), severity='warn'))

    seven = self._find_executable('7z') or self._find_executable('7zz') or self._find_executable('7za')
    checks.append(self._check('7zip', tr('7-Zip archives multi-parties', '7-Zip multi-part archives'), bool(seven), str(seven or tr('7z/7zz/7za absent', '7z/7zz/7za missing')), severity='warn'))
    bwrap = self._find_executable('bwrap')
    checks.append(self._check('bubblewrap', tr('Bubblewrap installeurs Windows', 'Bubblewrap for Windows installers'), bool(bwrap), str(bwrap or tr('bwrap absent · sandbox supplémentaire indisponible', 'bwrap missing · extra sandbox unavailable')), severity='warn'))
    helper = Path(__file__).resolve().parents[2] / 'gamedeck_launch.py'
    checks.append(self._check('steam-prereq-helper', tr('Prérequis Windows depuis l’accueil Steam', 'Windows prerequisites from the Steam home'), helper.is_file(), str(helper), severity='fail'))

    wine = self._find_executable('wine')
    if wine:
        ok, out, _ = self._run([wine, '--version'])
        checks.append(self._check('wine', 'Wine runnable', ok, out.splitlines()[0] if out else wine, severity='warn', path=wine))
    else:
        checks.append(self._check('wine', tr('Wine disponible', 'Wine available'), False, tr('wine absent (optionnel)', 'wine missing (optional)'), severity='warn'))

    flatpak = self._find_executable('flatpak')
    if flatpak:
        counts = {}
        scope_ok = True
        details = []
        for scope in ('user', 'system'):
            ok, out, _ = self._run([flatpak, 'list', '--app', f'--{scope}', '--columns=application'])
            if not ok:
                # Older Flatpak versions may not support --columns.
                ok, out, _ = self._run([flatpak, 'list', '--app', f'--{scope}'])
            if ok:
                counts[scope] = len([x for x in out.splitlines() if x.strip()])
                details.append(f'{scope}={counts[scope]}')
            else:
                counts[scope] = None
                scope_ok = False
                details.append(tr(f'{scope}=erreur', f'{scope}=error'))
        rok, remotes, _ = self._run([flatpak, 'remotes', '--columns=name'])
        has_flathub = rok and any(x.strip() == 'flathub' for x in remotes.splitlines())
        checks.append(self._check('flatpak', 'Flatpak user + system', scope_ok, ' · '.join(details), severity='warn', counts=counts))
        checks.append(self._check('flathub-remote', 'Remote Flathub', has_flathub, tr('flathub configuré', 'flathub set up') if has_flathub else tr('remote flathub absent', 'flathub remote missing'), severity='warn'))
    else:
        checks.append(self._check('flatpak', tr('Flatpak disponible', 'Flatpak available'), False, tr('flatpak absent', 'flatpak missing'), severity='warn'))
        checks.append(self._check('flathub-remote', 'Remote Flathub', False, tr('flatpak absent', 'flatpak missing'), severity='warn'))

    try:
        qst = self.app.qbit_manager.status()
    except Exception as e:
        qst = {'available': False, 'error': redact_text(e)}
    q_available = bool(qst.get('binary') or qst.get('managed_binary') or qst.get('available'))
    checks.append(self._check('qbittorrent-binary', tr('qBittorrent disponible', 'qBittorrent available'), q_available, qst.get('version') or qst.get('error') or qst.get('binary') or tr('absent', 'missing'), severity='warn'))
    if qst.get('managed'):
        detail=qst.get('repair_reason') or (tr('instance gérée cohérente', 'managed instance consistent') if qst.get('installed') else tr('installation gérée incomplète', 'managed install incomplete'))
        if qst.get('job',{}).get('phase')=='error':detail += tr(' · dernier échec: ', ' · last failure: ')+str(qst.get('job',{}).get('error') or '')
        checks.append(self._check('qbittorrent-managed-integrity',tr('Installation qBittorrent gérée', 'Managed qBittorrent install'),not qst.get('repair_required'),detail,severity='fail'))
    qcfg = settings.get('qbittorrent') or {}
    if q_available or qcfg.get('url'):
        qt = self.app.qbit.test()
        checks.append(self._check('qbittorrent-api', 'qBittorrent WebAPI', bool(qt.get('ok')), qt.get('webapi') or qt.get('error') or '', severity='warn'))
        if qt.get('ok'):
            try:
                prefs = self.app.qbit.client().preferences()
                one = bool(settings.get('one_download_at_a_time', True))
                queueing = bool(prefs.get('queueing_enabled'))
                max_dl = int(prefs.get('max_active_downloads', -1) or -1)
                policy_ok = (queueing and max_dl == 1) if one else not queueing
                detail = tr('réglage', 'setting')+f"={'ON' if one else 'OFF'} · qBittorrent queue={'ON' if queueing else 'OFF'} · max_dl={max_dl}"
                checks.append(self._check('download-queue-policy', tr('File de téléchargement', 'Download queue'), policy_ok, detail, severity='warn'))
            except Exception as exc:
                checks.append(self._check('download-queue-policy', tr('File de téléchargement', 'Download queue'), False, redact_text(exc), severity='warn'))

    try:
        ast = self.app.aria2_manager.status()
    except Exception as e:
        ast = {'available': False, 'error': redact_text(e)}
    checks.append(self._check('aria2', tr('aria2c disponible', 'aria2c available'), bool(ast.get('available')), ast.get('version') or ast.get('error') or tr('optionnel', 'optional'), severity='warn'))

    configured = self.app.providers.describe()
    # Keep disabled errors visible in Sources, without calling them active failures.
    providers = [p for p in configured if p.get('enabled') is not False]
    broken = [p.get('name') or p.get('id') for p in providers if p.get('loaded') is False]
    unhealthy = [p.get('name') or p.get('id') for p in providers if p.get('loaded') is not False and p.get('healthy') is False]
    checks.append(self._check('providers-loaded', tr('Sources chargeables', 'Sources loadable'), not broken, ', '.join(broken) if broken else tr(f'{len(providers)} source(s) active(s) sur {len(configured)} configurée(s)', f'{len(providers)} active source(s) of {len(configured)} set up')))
    checks.append(self._check('providers-health', tr('Santé des sources', 'Sources health'), not unhealthy, ', '.join(unhealthy) if unhealthy else tr('aucune source en erreur', 'no source in error'), severity='warn'))

    return {'uid': uid, 'checks': checks}
