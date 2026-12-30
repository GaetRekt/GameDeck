"""An extraction that runs out of room says the sizes.

Black Ops 4 · SteamRIP stopped at 89 % of its extraction with « Espace disque insuffisant pendant l'extraction » and
7-Zip's last lines: the Operations centre did not say how much the archive needed nor how much was free, so nothing
told whether freeing space would do, or whether something else had filled the disk meanwhile. On twelve
other games were being reinstalled at the same time: the room checked before the extraction (150.3 GiB to write,
enough free) was taken by them while it ran.

The room measured before the extraction (``note_room``, called where the budget is checked) is kept per destination,
and a failure for lack of space says: the size to extract, the space free when it started, and — when it fitted
then — that something else wrote on the disk meanwhile. The downloaded archive is kept: « Continuer l'installation »
starts the extraction again.
"""
import shutil
from pathlib import Path

from .i18n import tr

_ROOM = {}
_KEEP = 32
NO_ROOM_WORDS = ('no space left', 'not enough space', 'disk full', 'errno=28', 'errno 28')


def note_room(dest, total, free, reserve=0):
    """What the extraction into ``dest`` needs (bytes, reserve included) and what was free before it began."""
    key = str(Path(dest))
    _ROOM.pop(key, None)
    _ROOM[key] = (int(total or 0) + int(reserve or 0), int(free or 0))
    while len(_ROOM) > _KEEP:
        _ROOM.pop(next(iter(_ROOM)))


def noted(dest):
    """``(need, free at the start)`` noted for an extraction into ``dest``; ``(0, 0)`` when none was."""
    return _ROOM.get(str(Path(dest)), (0, 0))


def no_room(output):
    low = str(output or '').casefold()
    return any(word in low for word in NO_ROOM_WORDS)


def _gib(value):
    return f'{value / 1024 ** 3:.1f}'.replace('.', tr(',', '.'))


def _free_now(dest):
    path = Path(dest)
    while not path.exists() and path != path.parent:
        path = path.parent
    try:
        return shutil.disk_usage(path).free
    except OSError:
        return 0


def room_sentence(dest):
    need, free = _ROOM.get(str(Path(dest)), (0, 0))
    kept = tr('L’archive téléchargée est gardée : « Continuer l’installation » reprend l’extraction.',
              'The downloaded archive is kept: “Continue the install” starts the extraction again.')
    if need and free:
        said = tr(f'{_gib(need)} Go à extraire, {_gib(free)} Go libres au départ',
                  f'{_gib(need)} GB to extract, {_gib(free)} GB free when it started')
        if need <= free:
            said += tr(' : un autre transfert ou un jeu a écrit sur le disque pendant l’extraction',
                       ': another transfer or a game wrote on the disk during the extraction')
        return f'{said}. {kept}'
    now = _free_now(dest)
    return f'{tr(f"{_gib(now)} Go libres maintenant", f"{_gib(now)} GB free now")}. {kept}' if now else kept


def with_room(message, output, dest):
    """``message`` (from 7-Zip's failure) with the sizes put in front of its detail when the disk was full."""
    if not no_room(output):
        return message
    head, sep, tail = str(message).partition(tr(' · détail : ', ' · detail: '))
    return f'{head}{tr(" : ", ": ")}{room_sentence(dest)}{sep}{tail}'


__all__ = ['note_room', 'noted', 'no_room', 'room_sentence', 'with_room']
