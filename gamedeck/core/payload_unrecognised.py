"""What a downloaded payload holds when GameDeck recognised nothing in it.

Call of Duty: Black Ops II · RuTracker was one disc image of 18.8 GB; the analysis of
the finished transfer answered ``ok`` with no candidate and no word on why. The analysis now names the largest files
it could not place, so a format GameDeck does not open is said as such instead of looking like an empty download.
Only names, sizes and extensions are read; no file is opened.
"""
import stat
from pathlib import Path

from .payload_walk import shallow_first
from .i18n import tr

LIMIT = 5


def describe(root, max_files=5000):
    root = Path(root)
    try:
        files = [root] if root.is_file() else shallow_first(root, max_files)[0]
    except OSError:
        files = []
    base = root.parent if root.is_file() else root
    rows = []
    for path in files:
        try:
            st = path.lstat()
        except OSError:
            continue
        if stat.S_ISREG(st.st_mode):
            rows.append((st.st_size, path))
    rows.sort(key=lambda row: (-row[0], str(row[1])))
    listed = [{'relative': str(p.relative_to(base)).replace('\\', '/'), 'size': size, 'suffix': p.suffix.lower()}
              for size, p in rows[:LIMIT]]
    if not listed:
        return {'files': [], 'message': tr('Aucun fichier dans le téléchargement terminé.', 'No file in the finished download.')}
    first = listed[0]
    kind = (f'extension « {first["suffix"]} »' if first['suffix'] else tr('sans extension', 'no extension'))
    return {'files': listed,
            'message': tr(f'Aucun programme, installeur ni archive reconnu ; le plus gros fichier est {Path(first["relative"]).name} ({kind}).',
                          f'No program, installer or archive recognised; the largest file is {Path(first["relative"]).name} ({kind}).')}


def with_reason(analysis, root):
    """``analysis`` with ``unrecognised`` added when it has no candidate."""
    if isinstance(analysis, dict) and not analysis.get('candidates'):
        analysis = dict(analysis, unrecognised=describe(root))
    return analysis


__all__ = ['describe', 'with_reason']
