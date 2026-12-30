"""A direct download stops before it fills the disk, on the size the server gives.

Black Ops II · SteamRIP was announced at 11.8 GB by GameSourceHub and was a
33.1 GB file. The room shown before the download is judged on the announced size; the server's own length was known
from the first response and never compared with the free space. It is now: when what is left to receive does not fit,
with a small margin kept for the system, the download stops at once and says both sizes.

Seven downloads ran together with 63 GB free, and the disk
reached 0 bytes — the game running then could not save, the other plugins could not write their journal, and a
pause was refused (« Errno 28 »). Each download judged the free space as if it were alone. It now counts what the
other downloads on the same disk still have to write (`claim`), and a download that sees the disk fall under
`FLOOR` while it runs stops with the same message instead of filling it.
"""
import os
import shutil
import threading
import time
from pathlib import Path
from .i18n import tr

MARGIN = 256 * 1024 * 1024
FLOOR = 512 * 1024 * 1024      # Left free while a download runs
STALE_S = 180                  # a claimed file that has not grown for this long no longer counts
_CLAIMS = {}
_LOCK = threading.Lock()


def claim(target, total):
    """Note that ``target`` is being received, ``total`` bytes in all."""
    if total:
        with _LOCK:
            _CLAIMS[str(target)] = int(total)


def release(target):
    """``target`` is no longer being received (finished, failed or held): the others stop counting it."""
    with _LOCK:
        _CLAIMS.pop(str(target), None)


def _device(path):
    try:
        return os.stat(str(Path(path).parent)).st_dev
    except OSError:
        return None


def promised(target, now=None):
    """What the other downloads in progress on the disk of ``target`` still have to write."""
    now = time.time() if now is None else now
    here, owed = _device(target), 0
    with _LOCK:
        claims = list(_CLAIMS.items())
    for other, total in claims:
        try:
            st = os.stat(other)
            size, fresh = st.st_size, now - st.st_mtime < STALE_S
        except OSError:
            size, fresh = 0, False
        if other == str(target) or size >= total or not fresh:
            if other != str(target) and (size >= total or not fresh):
                with _LOCK:
                    if _CLAIMS.get(other) == total:_CLAIMS.pop(other, None)
            continue
        if here is not None and _device(other) == here:
            owed += total - size
    return owed


def running_low(target, disk_usage=shutil.disk_usage):
    """The message when the disk of ``target`` has fallen under FLOOR during a download, else ''."""
    try:
        free = int(disk_usage(str(Path(target).parent)).free)
    except (OSError, ValueError):
        return ''
    if free >= FLOOR:
        return ''
    return (tr(f'Espace insuffisant : il ne reste que {_gb(free)} sur ce disque, le téléchargement s’arrête avant de le '
            f'remplir. Libérer de la place ou mettre d’autres téléchargements en pause, puis le reprendre.', f'No space left for this download: only {_gb(free)} remain on this drive, so the download stops before filling it. Free some space or pause other downloads, then resume it.'))


def _gb(value):
    # As Steam writes it in the console's language (« 1,5 Go », « 1.5 GB »)
    return tr(f'{value / 1e9:.1f}'.replace('.', ',') + ' Go', f'{value / 1e9:.1f} GB')


def refusal(target, total, done=0, disk_usage=shutil.disk_usage):
    """The message when the rest of a ``total``-byte file cannot fit beside ``target``, else ''."""
    if not total or total <= done:
        return ''
    try:
        free = int(disk_usage(str(Path(target).parent)).free)
    except (OSError, ValueError):
        return ''
    rest, owed = int(total) - int(done), promised(target)
    if rest + owed + MARGIN <= free:
        return ''
    others = tr(f', dont {_gb(owed)} encore attendus par les autres téléchargements', f', of which {_gb(owed)} still expected by the other downloads') if owed else ''
    return (tr(f'Espace insuffisant : le fichier fait {_gb(total)} selon le serveur, il reste {_gb(rest)} à recevoir '
            f'et {_gb(free)} libres sur ce disque{others}. Libérer de la place ou choisir un autre stockage.', f'No space for this file: it is {_gb(total)} according to the server, {_gb(rest)} remain to receive and {_gb(free)} are free on this drive{others}. Free some space or choose another storage.'))


__all__ = ['FLOOR', 'MARGIN', 'claim', 'promised', 'refusal', 'release', 'running_low']
