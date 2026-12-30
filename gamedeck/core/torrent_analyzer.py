"""Payload discovery/classification for the torrent/direct-install pipeline."""
import re
from pathlib import Path

from .safety import is_elf, is_within
from .launcher_choice import is_macho
from .torrent_shared import _ARCHIVES, _TAR_SUFFIXES, _INSTALL_NAMES, _SKIP_NAMES, helper_exe
from .ysi import inspect_ysi; from .archive_below import payload_offset, system_packages
from .linux_installer import is_gog_installer
from .gog_payload import inspect_gog_payload
from .torrent_archive_choice import prefer_primary_archives, classify_opaque_payload;from .archives_beside_programs import drop_archives_beside_programs, never_offered
from .payload_walk import shallow_first

_BAD_LAUNCHER_RE=re.compile(r'^(?:unins\d+|createdump|notification_helper)(?:[._-]|$)|^(cleanup|touchup|unins(?:tall)?|uninstaller|activationui|dxsetup|vc_?redist|vcredist|quicksfv|setup|installer?)(?:[._-]|$)' r'|^(?:dxwebsetup|aux_?installer|registrationreminder|detectionui\w*|bugsplat\w*|bssndrpt\w*|syscheck|url)(?:[._-]|$)|setup$')  # Dawn of War II, Splinter Cell CT
_SECONDARY_LAUNCHER_RE=re.compile(r'(?:^|[._-])(friend|trial|benchmark|server|editor|config|settings|helper)(?:[._-]|$)')

from .torrent_launcher import BAD_LAUNCHER_DIRS, COMMON_NATIVE_WRAPPERS as _COMMON_NATIVE_WRAPPERS, launcher_adjust as _launcher_adjust_raw, preferred_native_wrapper, scriptish as _scriptish, settle_launchers
def _launcher_adjust(rel,name,size,kind,folder=None):return _launcher_adjust_raw(rel,name,size,kind,_BAD_LAUNCHER_RE,_SECONDARY_LAUNCHER_RE,folder)


class PayloadAnalyzerBase:
    def __init__(self, max_files=5000):
        self.max_files = max_files

    @staticmethod
    def _under(root, p):
        return is_within(p, root)

    def _classify(self, p):
        low = p.name.lower()
        if never_offered(p):return None
        suffix = p.suffix.lower()
        kind, runner, score = None, 'native', 0
        if suffix in _ARCHIVES or low.endswith(_TAR_SUFFIXES):
            if re.search(r'\.part0*[2-9]\d*\.rar$|\.part0*1\d+\.rar$|\.r\d\d$', low):
                return None
            kind, score = 'archive', 20
        elif re.search(r'\.(7z|zip)\.0*1$', low):
            kind, score = 'archive', 20
        elif re.search(r'\.(7z|zip)\.\d+$', low):
            return None
        elif suffix == '.msi': kind, runner, score = 'windows-installer', 'wine', 85
        elif suffix == '.exe':
            kind = 'windows-installer' if any(x in low for x in _INSTALL_NAMES) else 'windows-executable'
            runner = 'proton'
            score = 90 if kind == 'windows-installer' else 70
            if any(x in low for x in _SKIP_NAMES):
                score -= 60
            elif kind == 'windows-executable' and helper_exe(p.stem):   # Whole words, the name as written
                score -= 20
        elif suffix == '.appimage':
            kind, score = 'portable', 95
        elif suffix == '.run' and payload_offset(p) is not None: kind, runner, score = 'archive', 'native', 99   # A script followed by its game's archive
        elif suffix in {'.run', '.sh'} or (not suffix and is_gog_installer(p)):  # A hoster's opaque name, no extension (Broforce, Appnetica)
            ysi = inspect_ysi(p)
            if is_gog_installer(p):
                kind, runner, score = ('linux-installer-gog' if inspect_gog_payload(p) else 'linux-installer-unsupported'), 'native', 99
            elif ysi and ysi.get('supports_extract'):
                kind, runner, score = 'linux-installer', 'native', 99
            else:
                kind = 'script'   # A script that installs system packages is never run nor the game
                score = 1 if system_packages(p) else 80 if low == 'start.sh' else 75 if any(x in low for x in _INSTALL_NAMES) else 65
        elif not suffix and (inspect_ysi(p) or {}).get('supports_extract'): kind, runner, score = 'linux-installer', 'native', 99   # A YSI named « Celeste », no extension (LinuxRuleZ)
        elif (suffix in {'.x86_64', '.x86'} or (not suffix and is_elf(p))) and not is_macho(p):  # A macOS .app binary is no Linux program
            kind, score = 'native-executable', 70
        elif not suffix and _scriptish(p):
            kind, runner, score = 'script', 'native', (92 if low in _COMMON_NATIVE_WRAPPERS else 65)
        if not kind:
            return classify_opaque_payload(p)
        return kind, runner, score

    def analyze(self, root, recipe=None, rel_base=None, extra_filter=None, title=None):
        root = Path(root)
        recipe = dict(recipe or {})
        rows = []
        truncated = False
        if root.is_file():
            files = [root]
            base = root.parent
        else:
            base = root
            files, truncated = shallow_first(root, self.max_files)
        rel_base = Path(rel_base) if rel_base else base
        for p in files:
            if p != root and not self._under(base, p):
                continue
            if extra_filter and not extra_filter(p):
                continue
            classified = self._classify(p)
            if not classified:
                continue
            kind, runner, score = classified
            try:
                size = p.stat().st_size
            except OSError:
                size = 0
            rel = str(p.relative_to(rel_base)).replace('\\', '/')
            score += _launcher_adjust(rel, p.name, size, kind, p.parent)
            row = {'path': str(p), 'relative': rel, 'name': p.name, 'kind': kind, 'runner': runner, 'score': score, 'size': size}
            if (kind == 'windows-executable' and self.suspicious_launcher(p)
                    or kind == 'windows-installer' and any(part.casefold() in BAD_LAUNCHER_DIRS | {'install'} for part in Path(rel).parts[:-1])):
                row['installable'] = False
            if kind == 'linux-installer':
                row['installer'] = inspect_ysi(p) or {}
            elif kind == 'windows-installer' and p.suffix.lower() == '.exe':
                from .inno_components import component_policy
                policy = component_policy(p)
                if policy:
                    row['installer_component_policy'] = policy
            rows.append(row)
        entry = str(recipe.get('entry') or '').replace('\\', '/')
        if entry.startswith('./'):
            entry = entry[2:]
        if entry and '..' not in Path(entry).parts and not entry.startswith('/'):
            for row in rows:
                if row['relative'] == entry or ('/' not in entry and row['name'] == entry):
                    row['score'] += 1000
                    row['recipe_match'] = True
        from .launch_data import mark as launch_data;launch_data(rows, files, base)   # The package's launch_data.of names its entry
        prefer_primary_archives(rows);settle_launchers(rows, title);drop_archives_beside_programs(rows, files)   # The game's own program before its tools (launcher_choice)
        rows.sort(key=lambda x: (x.get('installable') is False, -x['score'], x['relative'].count('/'), len(x['relative']), x['relative'].lower()))  # A redistributable is never the recommended choice.
        out = {'root': str(root), 'candidates': rows, 'recommended': rows[0] if rows else None, 'recipe': recipe, 'truncated': truncated}
        from .store_edition import GDK, marked   # A Microsoft Store build, said before anything is tried
        if marked(str(p.relative_to(base)) for p in files if p == root or self._under(base, p)):
            out['store_edition'] = GDK
        from .server_package import server_only;out['server_only'] = server_only(rows)   # A dedicated server alone is asked about
        from .package_origin import mark as origin;origin(out, files, base)   # A CODEX edition is said, whatever the source's label
        return out

    @staticmethod
    def confident(analysis):
        rows=[x for x in analysis.get('candidates') or [] if x.get('kind') in {'windows-executable','native-executable','portable','script'} and int(x.get('score') or 0)>20 and not analysis.get('server_only')]
        if not rows:return False
        best=rows[0];second=rows[1] if len(rows)>1 else None
        return int(best.get('score') or 0)>=95 and (second is None or int(best.get('score') or 0)-int(second.get('score') or 0)>=12)

    @staticmethod
    def suspicious_launcher(path):
        p=Path(str(path or ''));parts=[x.casefold() for x in p.parts]
        return any(x in BAD_LAUNCHER_DIRS for x in parts[:-1]) or bool(_BAD_LAUNCHER_RE.search(p.stem.casefold()))
