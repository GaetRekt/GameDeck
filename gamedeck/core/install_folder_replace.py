"""« Écraser » a game folder that already has the game's name — asked for, never assumed.

A fresh install used to be named after its game and numbered when the name was taken (« Cuphead (2) »). The player
is offered the choice instead: overwrite the folder, or create « Cuphead (2) ». The preparation shows the
folder and, when it exists, both choices; « Créer » stays the default.

Overwriting never destroys anything before it is sure:
- the existing folder is moved aside (``.gd-replaced-<job>`` beside it, same drive, one rename) and the game is
  installed under its own name — an installer that writes its absolute path keeps a right one;
- once the install succeeds, the folder moved aside is deleted;
- if it fails or is cancelled, what it wrote is removed and the folder moved aside comes back to its name.
A folder that belongs to a game of the library, a link, or GameDeck's own data is never offered for overwriting.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from .safety import is_gamedeck_data_path, safe_id
from .i18n import tr

PREFIX = '.gd-replaced-'
RESTORE_STATES = {'error', 'cancelled', 'failed'}


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def replaceable(path, library_rows, home) -> str:
    """'' when ``path`` may be overwritten, otherwise why not (said to the player)."""
    path = Path(path)
    try:
        if path.is_symlink() or not path.is_dir():
            return tr('Ce dossier n’est pas un dossier ordinaire', 'This folder is not an ordinary folder')
        real = path.resolve()
    except OSError:
        return tr('Dossier illisible', 'Unreadable folder')
    if is_gamedeck_data_path(path, home):
        return tr('Dossier du Catalogue', 'Catalog folder')
    for row in library_rows or []:
        raw = str((row or {}).get('install_dir') or '').strip()
        if not raw:
            continue
        try:
            other = Path(raw).resolve()
        except OSError:
            continue
        if other == real or _within(other, real) or _within(real, other):
            return tr(f'Dossier du jeu installé « {str(row.get("title") or "")[:80]} »', f'Folder of the installed game « {str(row.get("title") or "")[:80]} »')
    return ''


def plan(base, title, library_rows, home) -> dict:
    """What the preparation shows: the folder the game goes into, and the choice when it exists."""
    from .install_folder_name import readable_name, _usable
    name = readable_name(title)
    base = Path(base)
    if not name:
        return {'ok': True, 'name': '', 'exists': False}
    target = base / name
    if not (target.exists() or target.is_symlink()):
        return {'ok': True, 'name': name, 'path': str(target), 'exists': False}
    alternative = next((f'{name} ({n})' for n in range(2, 51) if _usable(base, f'{name} ({n})', home, set())), '')
    refused = replaceable(target, library_rows, home)
    return {'ok': True, 'name': name, 'path': str(target), 'exists': True, 'alternative': alternative,
            'replaceable': not refused, **({'replace_refused': refused} if refused else {})}


def move_aside(base: Path, name: str, jid: str) -> Path:
    """The existing folder, renamed beside itself; the path it now has."""
    aside = Path(base) / f'{PREFIX}{safe_id(jid)}'
    if aside.exists() or aside.is_symlink():
        raise RuntimeError(tr('Un ancien dossier mis de côté est encore là : rien n’est remplacé', 'An old folder set aside is still there: nothing is replaced'))
    (Path(base) / name).rename(aside)
    return aside


def _safe_aside(raw, target) -> Path | None:
    aside = Path(str(raw or ''))
    if not aside.name.startswith(PREFIX) or aside.parent != Path(target).parent or aside.is_symlink():
        return None
    return aside


def settle(row, home=None) -> dict:
    """For a job that moved a folder aside: delete it after success, put it back after failure. The fields to patch
    into the job ({} when there is nothing to do)."""
    raw, target = row.get('replaced_aside'), row.get('replace_target_path')
    if not raw or not target:
        return {}
    status = str(row.get('status') or '')
    aside, target = _safe_aside(raw, target), Path(str(target))
    if aside is None:
        return {'replaced_aside': '', 'replace_target_path': ''}
    if status == 'installed':
        if aside.exists():
            shutil.rmtree(aside, ignore_errors=True)
        return {'replaced_aside': '', 'replace_target_path': '', 'replaced_folder': True}
    if status not in RESTORE_STATES or row.get('installer_pid'):
        return {}
    if not aside.exists():
        return {'replaced_aside': '', 'replace_target_path': ''}
    if target.exists() and not target.is_symlink():
        shutil.rmtree(target, ignore_errors=True)   # what this job wrote under the name it took
    if target.exists() or target.is_symlink():
        return {}
    aside.rename(target)
    return {'replaced_aside': '', 'replace_target_path': '', 'replaced_folder_restored': True}


def settle_jobs(pipe, rows):
    """The sweep the job list runs: each job that moved a folder aside and has ended is settled once."""
    todo = [row for row in rows or [] if isinstance(row, dict) and row.get('replaced_aside')]
    for row in todo:
        try:
            from .install_cancel import holds_a_game
            if row.get('status') != 'installed' and holds_a_game(pipe, row.get('replace_target_path') or '/nonexistent'):
                continue   # a game of the library lies there now: neither it nor the folder set aside is touched
            patch = settle(row, getattr(pipe, 'home', None))
        except OSError:
            patch = {}
        if patch:
            row.update(patch)
            try:
                pipe._patch(row['id'], **patch)
            except Exception:
                pass
    return rows
