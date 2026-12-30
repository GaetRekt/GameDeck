"""Shared constants/helpers for the torrent install pipeline.

Kept separate so TorrentPipeline can be decomposed without circular imports while
preserving the public re-exports from ``gamedeck.core.torrent_pipeline``.
"""
import re
from pathlib import Path
import threading

from .redaction import redact_text
from .i18n import tr
from .start_menu_links import tool_program as helper_exe   # A tool beside the game, by whole words (_HELPER_EXE_RE below stays, in whole words, for older readers)

_ARCHIVES = {'.zip', '.tar', '.tgz', '.gz', '.bz2', '.xz', '.7z', '.rar', '.zst', '.iso'}  # A disc image, opened by 7-Zip
_TAR_SUFFIXES = ('.tar', '.tar.gz', '.tgz', '.tar.bz2', '.tbz2', '.tar.xz', '.txz')
_INSTALL_NAMES = ('setup', 'install', 'installer')
_HELPER_EXE_RE = (r'\b(update|updater|patch|patcher|crash ?(?:handler|reporter|report|sender|dump|pad)|report|reporter|config|settings|'
                  r'prelaunch|launcherhelper|benchmark|dedicated|server|editor|modtool|cefprocess|helper|notifications?|anticheat|battleye)\b')
_SKIP_NAMES = ('unins', 'uninstall', 'redist', 'vc_redist', 'vcredist', 'dxsetup', 'directx', 'crashpad',
               'unitycrashhandler', 'crashhandler', 'dotnet', 'physx', 'oalinst', 'ue4prereq', 'texmod', 'reshade')   #
_WINE_STUB_DIRS = {'internet explorer', 'windows media player', 'windows nt', 'windows photo viewer',
                   'windows defender', 'windowspowershell', 'common files', 'microsoft.net', 'dotnet'}
_SYSTEM_TOP = {'windows', 'users', 'programdata'}

MAX_STORED_CANDIDATES = 40
MAX_ARCHIVE_ENTRIES = 250_000
MAX_ARCHIVE_UNPACKED = 512 * 1024 ** 3
MAX_ARCHIVE_FILE = 256 * 1024 ** 3
MAX_ARCHIVE_RATIO = 50_000
ARCHIVE_RESERVE_BYTES = 512 * 1024 ** 2

_ENQUEUE_LOCK_INIT = threading.Lock()

def enqueue_lock(owner):
    """Return the per-pipeline enqueue lock, lazily for legacy mixin users.

    Real :class:`TorrentPipeline` instances create ``_enqueue_lock`` during state
    initialization.  Older compatibility/test consumers instantiate the transfer
    mixins directly, so create the same RLock exactly once without weakening the
    check-then-reserve critical section.
    """
    lock = getattr(owner, '_enqueue_lock', None)
    if lock is not None:
        return lock
    with _ENQUEUE_LOCK_INIT:
        lock = getattr(owner, '_enqueue_lock', None)
        if lock is None:
            lock = threading.RLock()
            setattr(owner, '_enqueue_lock', lock)
        return lock

def _slim(a):
    """Jobs are polled by the UI: keep the persisted analysis small."""
    out = dict(a)
    out['candidates'] = list(a.get('candidates') or [])[:MAX_STORED_CANDIDATES]
    return out

def _friendly_7z_error(output, archive, stage):
    """Turn a noisy 7-Zip failure into one short actionable message."""
    low = str(output or '').lower()
    name = Path(str(archive)).name
    if 'wrong password' in low or 'can not open encrypted' in low or 'cannot open encrypted' in low:
        msg = tr('Archive protégée par mot de passe : non prise en charge', 'Password-protected archive: not supported')
    elif 'no space left' in low or 'not enough space' in low or 'disk full' in low:
        msg = tr('Espace disque insuffisant pendant l’extraction', 'Not enough space on the disk during extraction')
    elif 'missing volume' in low or 'unexpected end of archive' in low or 'cannot find volume' in low or 'there are some data after the end' in low:
        msg = tr(f'Volume manquant ou incomplet pour {name} : vérifier que toutes les parties (.001, .002…) sont complètement téléchargées', f'Missing or incomplete volume for {name}: check that every part (.001, .002…) is fully downloaded')
    elif 'crc failed' in low or 'data error' in low or 'headers error' in low or 'unsupported method' in low or 'is not archive' in low or 'cannot open the file as' in low:
        msg = tr(f'Archive corrompue ou illisible ({name}) : retélécharger le fichier ou le volume en cause', f'Corrupt or unreadable archive ({name}): download the file or the volume at fault again')
    else:
        msg = tr(f'Échec 7-Zip ({stage}) sur {name}', f'7-Zip failed ({stage}) on {name}')
    # The volume 7-Zip looked for is said first — the end of the listing hid it.
    missing = re.search(r'missing volume\s*:\s*([^\r\n]{1,120})', str(output or ''), re.I)
    if missing:
        msg = tr(f'Volume manquant pour {name} : 7-Zip cherche « {Path(missing.group(1).strip()).name} »', f'Missing volume for {name}: 7-Zip looks for « {Path(missing.group(1).strip()).name} »')
    tail = redact_text(' '.join(str(output or '').split())[-240:])
    return f'{msg}{tr(" · détail : ", " · detail: ")}{tail}' if tail else msg

TRANSFER_STATES = {'queued', 'downloading', 'paused', 'ready', 'torrent-error'}
TERMINAL_STATES = {'installed', 'cancelled'}
