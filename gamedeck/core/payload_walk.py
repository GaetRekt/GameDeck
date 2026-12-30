"""The walk of an unpacked tree for the payload analysis."""
import os
from pathlib import Path


def shallow_first(root, limit):
    """The files of ``root``, level by level, and whether the walk stopped at ``limit`` entries.

    A game's program sits near the top of its folder; its data lie deep below. The walk went down one branch to its end
    before the next, so a game with more files than the limit could be judged on its data alone. SplitDeck report
    : Factorio, 11 876 files and 1 636 folders; 5 000 entries were spent in ``data/`` before
    ``bin/x64/factorio.exe`` was reached, and a scenario's ``blueprint.zip`` was taken for the archive of the game.
    Entries are counted as before (files and folders); links are not followed."""
    files, seen, level = [], 0, [Path(root)]
    while level:
        deeper = []
        for folder in level:
            try:
                with os.scandir(folder) as found:
                    entries = sorted(found, key=lambda entry: entry.name)
            except OSError:
                continue
            for entry in entries:
                if seen >= limit:
                    return files, True
                seen += 1
                try:
                    if entry.is_symlink():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        deeper.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False):
                        files.append(Path(entry.path))
                except OSError:
                    continue
        level = deeper
    return files, False


__all__ = ['shallow_first']
