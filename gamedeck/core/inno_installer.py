"""Bounded identification and fixed arguments for an identified Inno Setup PE."""
import re
from pathlib import Path
from .i18n import tr

SCAN_LIMIT = 16 * 1024 * 1024
BLOCK = 256 * 1024
_MARKER = re.compile(rb'Inno Setup Setup Data \((\d+)\.(\d+)\.(\d+)(?:[^\x00\r\n)]{0,40})\)')


def is_windows_pe(path):
    try:
        p = Path(path)
        if p.is_symlink() or not p.is_file():
            return False
        with p.open('rb') as fh:
            header = fh.read(64)
            if len(header) < 64 or header[:2] != b'MZ':
                return False
            offset = int.from_bytes(header[60:64], 'little')
            if not 64 <= offset <= 1024 * 1024:
                return False
            fh.seek(offset)
            return fh.read(4) == b'PE\0\0'
    except OSError:
        return False


def inspect_inno(path):
    if not is_windows_pe(path):
        return None
    try:
        with Path(path).open('rb') as fh:
            remaining, tail = SCAN_LIMIT, b''
            while remaining:
                chunk = fh.read(min(BLOCK, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                match = _MARKER.search(tail + chunk)
                if match:
                    version = tuple(int(v) for v in match.groups())
                    return {'format': 'Inno Setup', 'version': '.'.join(map(str, version)),
                            'silent_supported': version >= (5, 5, 0) and version[0] in (5, 6)}
                tail = chunk[-128:]
    except OSError:
        pass
    return None


def windows_path(path):
    raw = str(Path(path))
    if not raw.startswith('/') or any(c in raw for c in ('\0', '\r', '\n')):
        raise ValueError(tr('Chemin Windows invalide', 'Invalid Windows path'))
    return 'Z:' + raw.replace('/', '\\')


def inno_arguments(destination, logfile):
    # Official Inno switches only; no provider-supplied command line or fake %
    # parsed from /LOG, whose format is explicitly not a machine-readable API.
    # No /NOICONS — the setup's Start Menu shortcuts, made in the game's own prefix (winemenubuilder off: nothing
    # reaches the console's menus), say which program is the game (start_menu_links)
    return ['/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-',
            '/NOCLOSEAPPLICATIONS', '/NOFORCECLOSEAPPLICATIONS', '/NORESTARTAPPLICATIONS',
            '/DIR=' + windows_path(destination), '/LOG=' + windows_path(logfile)]
