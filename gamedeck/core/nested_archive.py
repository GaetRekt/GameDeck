"""An archive found in an unpacked archive is opened only when it can be what carries the game.

When the unpacked tree showed no program but held an archive, GameDeck unpacked that archive in turn and judged it
alone. Right for a release that wraps the game in a second archive; wrong for a game whose own data hold archives.
Factorio's main RAR unpacked well (11 876 files, 1.9 GB), the program
was not seen, and ``Factorio/data/base/scenarios/supply/blueprint.zip`` (2.3 MB) was unpacked instead; « aucun
programme », both trees removed, nothing installed.

An archive deep in the tree that weighs little beside the rest is the game's data: the tree is kept as it is and the
usual choice of the program follows. A wrapped game — an archive near the top, or archives that make up most of the
bytes (volumes of a set included) — is opened as before.
"""
import os
import re
from pathlib import Path

from .torrent_shared import _ARCHIVES, _TAR_SUFFIXES

DATA_DEPTH = 3        # parts of the archive's path below the unpacked root, its own name included
SHARE = 0.10          # archives under a tenth of the unpacked bytes, deep in the tree: data of the game
MAX_WALK = 200_000
_VOLUME = re.compile(r'\.(?:r\d\d|part\d+\.rar|(?:7z|zip)\.\d+)$')


def _archive_like(name):
    low = name.lower()
    return Path(low).suffix in _ARCHIVES or low.endswith(_TAR_SUFFIXES) or bool(_VOLUME.search(low))


def weights(root):
    """``(archive bytes, all bytes)`` of the files under ``root``; links are not followed."""
    archives = total = seen = 0
    for folder, _dirs, names in os.walk(root):
        for name in names:
            seen += 1
            if seen > MAX_WALK:
                return archives, total
            try:
                size = os.lstat(os.path.join(folder, name)).st_size
            except OSError:
                continue
            total += size
            if _archive_like(name):
                archives += size
    return archives, total


def holds_the_game(analysis, nested):
    """False for an archive that is part of a game's data; True when it may be the game (the former rule)."""
    relative = str((nested or {}).get('relative') or '')
    if len(Path(relative).parts) < DATA_DEPTH:
        return True
    archives, total = weights((analysis or {}).get('root') or '')
    return total <= 0 or archives >= SHARE * total


def unless_data(pipe, job, analysis, nested, programs):
    """``nested`` unchanged, or None when the unpacked tree shows no program and that archive is the game's data: the
    tree is then placed as it is and its program chosen like any other."""
    if not nested or nested.get('kind') != 'archive' or programs or holds_the_game(analysis, nested):
        return nested
    pipe._trace_install(job['id'], 'nested-kept', 'Archive interne laissée parmi les données du jeu',
                        archive=nested.get('relative') or '', truncated=bool((analysis or {}).get('truncated')))
    return None


__all__ = ['DATA_DEPTH', 'SHARE', 'holds_the_game', 'unless_data', 'weights']
