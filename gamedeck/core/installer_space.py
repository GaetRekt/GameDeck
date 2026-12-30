"""A setup that cannot fit is not started: the room it needs is said before anything is written.

A GOG game installed from a torrent ran its setup on a disk with too little room. The setup wrote half of the game,
filled the disk (143 MB left) and stopped; the line said « Installer ended with code 5 » and nothing told that the disk
was the cause.

Before a tracked setup starts, the room it needs is estimated from what it unpacks: the setup itself and its data
volumes beside it (``setup_game.exe`` with ``setup_game-1.bin``…, a repack's ``setup.exe`` with its ``*.bin``), a lower
bound of the installed size — what is installed is never smaller than its compressed volumes — plus ``RESERVE`` for
the prefix and the setup's own work. What an earlier attempt of the same job already wrote in its folder is room the
setup takes again and counts as free. When the disk of the destination has less, the installation is refused with
« Espace insuffisant : X Go nécessaires, Y Go libres » and waits for the room like an archive does
(``install_room_wait``): it starts again by itself once the room is freed, the downloaded files are kept.

Files of another setup in the same folder (a DLC's own ``setup_dlc.exe`` and its volumes), sub-folders (extras,
redistributables) and links are not counted.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .install_room_wait import RoomShort, free_at, gb
from .i18n import tr

RESERVE = 1024 ** 3
VOLUME_SUFFIXES = {'.bin', '.cab', '.dat', '.7z', '.rar', '.zip', '.001', '.pak', '.arc', '.bf', '.doi'}
PROGRAM_SUFFIXES = {'.exe', '.msi'}
WALK = 200_000


def _stem(name):
    return Path(name).stem.casefold()


def setup_bytes(selected):
    """Bytes of the setup ``selected`` and of the data volumes beside it that belong to it."""
    selected = Path(selected)
    try:
        entries = list(os.scandir(selected.parent))
    except OSError:
        return 0
    own = _stem(selected.name)
    others = [_stem(e.name) for e in entries if Path(e.name).suffix.casefold() in PROGRAM_SUFFIXES
              and e.name != selected.name and _stem(e.name) != own]
    total = 0
    for entry in entries:
        try:
            if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                continue
            name, suffix = entry.name.casefold(), Path(entry.name).suffix.casefold()
            if entry.name == selected.name:
                total += entry.stat(follow_symlinks=False).st_size
                continue
            if suffix in PROGRAM_SUFFIXES:
                continue
            # setup_game-1.bin is setup_game's; setup_dlc-1.bin beside setup.exe is setup_dlc's: the longest setup name
            # a file starts with owns it. A volume no setup names (a repack's fg-01.bin) belongs to the one run.
            owners = [stem for stem in [own, *others] if stem and name.startswith(stem)]
            mine = max(owners, key=len) == own if owners else (suffix in VOLUME_SUFFIXES or suffix[1:].isdigit())
            if mine:
                total += entry.stat(follow_symlinks=False).st_size
        except OSError:
            continue
    return total


def written_bytes(folder):
    """Bytes already in ``folder`` (links not followed); 0 when it does not exist."""
    folder = Path(folder)
    if folder.is_symlink() or not folder.is_dir():
        return 0
    size = seen = 0
    for base, _dirs, names in os.walk(folder, followlinks=False):
        for name in names:
            try:
                size += os.lstat(os.path.join(base, name)).st_size
            except OSError:
                pass
            seen += 1
        if seen >= WALK:
            break
    return size


def short_sentence(need, free):
    """« Espace insuffisant : X Go nécessaires, Y Go libres » and what happens next."""
    missing = max(0, int(need) - int(free))
    return tr(f'Espace insuffisant : {gb(need)} nécessaires, {gb(free)} libres (il manque {gb(missing)}). '
              'L’installation reprend seule dès que la place est libérée ; les fichiers téléchargés sont gardés.',
              f'Not enough space: {gb(need)} needed, {gb(free)} free ({gb(missing)} missing). '
              'The installation starts again by itself once the room is freed; the downloaded files are kept.')


def check_setup_room(selected, destination, already=None):
    """Raise ``RoomShort`` (kind ``install``) when the disk of ``destination`` cannot take the setup ``selected``.

    ``already``: a folder an earlier attempt of the same job wrote into (its bytes are taken again). Unknown sizes or
    an unreadable disk never refuse: the check only stops what certainly cannot fit."""
    payload = setup_bytes(selected)
    if payload <= 0:
        return None
    need = payload + RESERVE
    free = free_at(destination)
    if free is None:
        return None
    need = max(0, need - (written_bytes(already) if already else 0))   # what the disk must still take
    if free >= need:
        return {'need': need, 'free': free}
    raise RoomShort(short_sentence(need, free), need, free, str(destination), kind='install')


def setup_room(pipe, job, selected):
    """The check for the tracked setup of ``job``: into its own folder for an installation (which an earlier attempt of
    this job may have begun to fill), beside the game for an update (installed aside, then moved in)."""
    if job.get('id') in getattr(pipe, '_inno_runs', {}):
        return None   # already running: what it wrote is its own
    if job.get('update_mode'):
        target = pipe._update_target(job)
        return check_setup_room(selected, target.parent) if target else None
    final = Path(pipe._final_dir(job))
    from .torrent_inno_paths import MARKER
    marker = final / MARKER
    ours = False
    try:
        ours = not final.is_symlink() and marker.is_file() and not marker.is_symlink() and marker.stat().st_size <= 4096 \
            and json.loads(marker.read_text()).get('job_id') == job.get('id')
    except (OSError, ValueError, AttributeError):
        ours = False
    return check_setup_room(selected, final, final if ours else None)


__all__ = ['RESERVE', 'check_setup_room', 'setup_bytes', 'setup_room', 'short_sentence', 'written_bytes']
