"""Of two archives of a release, the one that holds the game first.

Mall: Tidy Up Together (RuTracker 1.0) came as ``Online Fix.rar`` (three files, 985 609 bytes
unpacked) and ``Mall.Tidy.Up.Together.zip`` (1.28 GB, the game), both rated 20. GameDeck unpacked the fix, found no
program, and put the job in error: the main archive could no longer be chosen.

An archive whose name or folder says fix, crack, patch, update, DLC or unlocker goes under the archives that do not; of
archives still at the same score, the biggest comes first. The « repair » archives keep their own rule
(``torrent_archive_choice``).
"""
import re
from pathlib import Path

from .i18n import tr

SIDE = re.compile(r'(?i)(?<![a-z])(fix|crack|patch|update|hotfix|online\W?fix|dlc|unlocker)(?![a-z])')
REPAIR = re.compile(r'(?:^|[._ -])repair(?:$|[._ -])', re.I)
SET_BACK = 20


def _side(row):
    rel = Path(str(row.get('relative') or ''))
    return any(SIDE.search(part) for part in (*rel.parts[:-1], rel.stem))


def rank_archives(rows):
    """Adjusts the scores of the archives among ``rows`` in place."""
    archives = [r for r in rows if r.get('kind') == 'archive' and not r.get('recipe_match') and not REPAIR.search(Path(str(r.get('name') or '')).stem)]
    if len(archives) < 2:
        return rows
    main = [r for r in archives if not _side(r)]
    if main:
        for row in archives:
            if _side(row):
                row['score'] -= SET_BACK
                row['selection_note'] = tr('Archive annexe (correctif, crack, mise à jour) ; l’archive du jeu est présente aussi',
                                           'Side archive (fix, crack, update); the game’s archive is present as well')
    best = max(r['score'] for r in archives)
    tied = [r for r in archives if r['score'] == best]
    if len(tied) > 1:
        max(tied, key=lambda r: int(r.get('size') or 0))['score'] += 1
    return rows


def other_archives(job, archive):
    """The names of the archives of ``job``'s download other than ``archive``, as its last analysis listed them."""
    rows = ((job or {}).get('analysis') or {}).get('candidates') or []
    here = str(archive or '')
    return [str(r.get('relative') or '') for r in rows if isinstance(r, dict) and r.get('kind') == 'archive'
            and str(r.get('path') or '') != here and r.get('relative')]


__all__ = ['other_archives', 'rank_archives']
