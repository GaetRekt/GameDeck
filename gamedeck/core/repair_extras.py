"""The « Fix Repair » archive that comes with a game is kept beside it, not deleted with the download.

Remnant: From the Ashes came as two archives, the game
(``…-OFME.part1.rar``, installed) and ``Fix Repair/RFtA_Fix_Repair_Steam.rar`` (rightly not chosen as the game). Once
installed the download folder was deleted, the repair archive with it; the game then stayed without a window, and the
one file meant for that case was gone.

Now such archives (a name or folder saying « repair », the auxiliary archives ``torrent_archive_choice`` already sets
aside) are copied into ``<game>/.gamedeck-extras/`` before the download is cleaned, and when the game does not start the
crash window names them and says how they are applied. Nothing is extracted or applied by GameDeck itself.
"""
import os
import re
import shutil
from pathlib import Path

from .archive_signature import archive_format
from .i18n import tr

FOLDER = '.gamedeck-extras'
MAX_FILES = 4000
MAX_BYTES = 2 * 1024 ** 3          # a repair archive is small; anything bigger is not one
REPAIR = re.compile(r'(?:^|[._ /-])(?:fix[._ -]?)?repair(?:$|[._ /-])', re.I)
SECONDARY_VOLUME = re.compile(r'\.(?:r|z)\d{2,3}$|\.part(?:0*[2-9]|\d{2,})\.rar$', re.I)


def repair_archives(root, chosen=None):
    """The repair archives found under ``root`` (bounded walk), the chosen game archive and secondary volumes excepted.

    The walk stops at ``MAX_FILES`` entries as it goes: the whole tree of a download in loose files (tens of thousands)
    was listed and sorted first, with the chosen archive resolved again for each file."""
    root = Path(root)
    if not root.is_dir():
        return []
    try:
        chosen = Path(chosen).resolve() if chosen else None
    except (OSError, RuntimeError):
        chosen = None
    found, seen = [], 0
    for folder, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            seen += 1
            if seen > MAX_FILES:
                return found
            p = Path(folder) / name
            try:
                if not p.is_file() or (chosen and name == chosen.name and p.resolve() == chosen):
                    continue
                rel = str(p.relative_to(root)).replace('\\', '/')
                if not REPAIR.search(rel) or SECONDARY_VOLUME.search(p.name) or p.stat().st_size > MAX_BYTES or not archive_format(p):
                    continue
            except OSError:
                continue
            found.append(p)
        seen += len(dirs)
        if seen > MAX_FILES:
            return found
    return found


def keep(root, chosen, game_dir):
    """Copies the repair archives into ``<game_dir>/.gamedeck-extras``; returns the names kept (never raises)."""
    kept = []
    try:
        archives = repair_archives(root, chosen)
        if not archives or not game_dir:
            return kept
        dest = Path(game_dir) / FOLDER
        dest.mkdir(parents=True, exist_ok=True)
        for p in archives:
            try:
                shutil.copy2(p, dest / p.name)
                kept.append(p.name)
            except OSError:
                continue
    except Exception:
        return kept
    return kept


def keep_for_job(pipe, job, chosen, game_dir):
    """``keep`` for an install under way: the download's payload, the install trace told; never raises."""
    try:
        kept = keep(pipe._payload_root(job), chosen, game_dir)
        if kept:
            pipe._trace_install(job['id'], 'repair-kept', 'Archive de réparation gardée avec le jeu', files=kept)
        return kept
    except Exception:
        return []


def kept_in(game_dir):
    folder = Path(str(game_dir or '')) / FOLDER
    try:
        return sorted(p.name for p in folder.iterdir() if p.is_file()) if str(game_dir or '') and folder.is_dir() else []
    except OSError:
        return []


def hint(game):
    """The crash window's sentence when repair archives were kept with the game, '' otherwise."""
    game = game if isinstance(game, dict) else {}
    names = kept_in(game.get('install_dir'))
    if not names:
        return ''
    return tr(f"La source fournissait une archive de réparation, gardée dans le dossier du jeu ({FOLDER}) : {', '.join(names[:3])}. "
              "Elle s'applique en extrayant son contenu dans le dossier du jeu, en remplaçant les fichiers.",
              f"The source supplied a repair archive, kept in the game folder ({FOLDER}): {', '.join(names[:3])}. "
              "It is applied by extracting its content into the game folder, replacing the files.")


__all__ = ['FOLDER', 'hint', 'keep', 'keep_for_job', 'kept_in', 'repair_archives']
