"""A GOG installer for Linux that carries a file cut in parts.

Slay the Princess, 12.5 GB. Its one big file is stored as ``game/game/archive.rpa.split00``
and ``.split01`` (4 194 304 000 bytes, then the rest), ``support/split_files`` names it (``./game/game/archive.rpa``),
and the installer's own ``postinst.sh`` — one of the texts GameDeck knows — does ``cat file.split* > file`` then
removes the parts. GameDeck refused every installer with such a list: the game stayed at « prêt » with no word.

The installer is still never run. What its script would do is done here, on the extracted files, only when the layout
is exactly the one that script joins: every listed file is absent itself, its parts are numbered from 00 without a
gap, and no part belongs to an unlisted file. Anything else is refused as before.
"""
import os
import re
from pathlib import Path
from .i18n import tr

LIST = 'data/noarch/support/split_files'
NOARCH = 'data/noarch/'
_PART = re.compile(r'\.split(\d\d)$')
MAX_FILES, MAX_PARTS = 64, 100


def split_plan(names, sizes, listing):
    """``[{target, parts, bytes}]`` (paths relative to ``data/noarch``) for the cut files of an installer, ``[]`` when
    it has none, ``None`` when what it holds is not the layout its script joins. ``listing`` is the text of
    ``support/split_files``, or None when the installer has no such file."""
    parts = sorted(name for name in names if _PART.search(name))
    lists = [name for name in names if name.startswith(LIST)]
    if listing is None:
        return None if parts or lists else []
    if lists != [LIST]:
        return None                                   # a list per extension: another script joins those
    plan, owned = [], set()
    lines = [line.strip() for line in str(listing).replace('\r\n', '\n').split('\n') if line.strip()]
    if not lines or len(lines) > MAX_FILES or len(set(lines)) != len(lines):
        return None
    for line in lines:
        relative = line[2:] if line.startswith('./') else line
        pieces = relative.split('/')
        if not relative or relative.startswith('/') or any(piece in ('', '.', '..') for piece in pieces) or '\0' in relative:
            return None
        target = NOARCH + relative
        mine = sorted(name for name in parts if name[:-8] == target)
        if target in names or not mine or len(mine) > MAX_PARTS:
            return None
        if [int(_PART.search(name).group(1)) for name in mine] != list(range(len(mine))):
            return None                               # a part is missing: the file would be cut short
        owned.update(mine)
        plan.append({'target': relative, 'parts': [name[len(NOARCH):] for name in mine],
                     'bytes': sum(int(sizes[name]) for name in mine)})
    return plan if owned == set(parts) else None      # a part of a file the list does not name


def join(noarch, plan, check=None, block=8 * 1024 * 1024):
    """Write each cut file from its parts, in order, as the installer's script would; the parts go one by one, so the
    disk never holds the file twice. The first part becomes the file: it is not copied."""
    noarch = Path(noarch)
    for entry in plan or []:
        target = noarch / entry['target']
        parts = [noarch / name for name in entry['parts']]
        if target.exists() or target.is_symlink() or any(part.is_symlink() or not part.is_file() for part in parts):
            raise RuntimeError(tr('Installeur GOG : fichier découpé incomplet après extraction', 'GOG installer: split file incomplete after extraction'))
        os.replace(parts[0], target)
        with open(target, 'ab') as out:
            for part in parts[1:]:
                with open(part, 'rb') as source:
                    while True:
                        if check:
                            check()
                        chunk = source.read(block)
                        if not chunk:
                            break
                        out.write(chunk)
                part.unlink()
        if target.stat().st_size != entry['bytes']:
            raise RuntimeError(tr('Installeur GOG : fichier découpé de taille inattendue une fois assemblé', 'GOG installer: split file of unexpected size once assembled'))
    if plan:
        # Joined: left in place, the list would make the installer's script cut the file to nothing if it were ever run.
        (noarch / 'support/split_files').unlink(missing_ok=True)


__all__ = ['LIST', 'join', 'split_plan']
