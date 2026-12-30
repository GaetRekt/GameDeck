"""The folder a fresh installation goes into is named after the game.

On a console, the 15 games GameDeck had installed from GameSourceHub sat in folders named after
their source — ``gsh-DODI-rel_45fba243379db1a9c913_method_pkg-c339332151-rev-457ffea78-a597ea1984`` for Hollow
Knight — next to the user's own ``Hollow Knight``-like folders. A new installation now goes into a folder named after
its title (« Hollow Knight », then « Hollow Knight (2) » when that one is taken).

The name is chosen once per job and kept in the job (``install_folder``): a reload, a resume, an Inno installer that
checks its marker, an update overlay — everything that asks again for the job's folder gets the same one. The choice is
made inside the job store's own transaction, so two jobs starting together never take the same name. A job that already
has its folder under the former name (begun before this version) keeps it, and so does a job without a usable title.
"""
from __future__ import annotations

import re
from pathlib import Path

from .safety import gamedeck_data_root, is_gamedeck_data_path

_FORBIDDEN = re.compile(r'[\x00-\x1f\x7f/\\:*?"<>|]+')
MAX_LEN = 80
MAX_TRIES = 50


def readable_name(title) -> str:
    """A title as a folder name: path and shell-hostile signs out, spaces kept; '' when nothing usable is left."""
    # « Borderlands The Pre-Sequel – » came from a title cut after its dash; a trailing en or em dash goes too.
    text = _FORBIDDEN.sub(' ', str(title or ''))
    text = re.sub(r'\s+', ' ', text).strip(' .-–—')
    if len(text) > MAX_LEN:
        text = text[:MAX_LEN].rstrip(' .-–—')
    return '' if text in {'', '.', '..'} else text


def _plain(name) -> bool:
    """A kept name is one folder below the games folder, never a path."""
    name = str(name or '')
    return bool(name) and name == Path(name).name and name not in {'.', '..'} and not _FORBIDDEN.search(name)


def _usable(base: Path, name: str, home, taken) -> bool:
    if name.casefold() in taken:
        return False
    path = base / name
    try:
        if path.exists() or path.is_symlink():
            return False
        data = gamedeck_data_root(home)
        if base.resolve() == data.parent.resolve() and name.casefold() == data.name.casefold():
            return False
    except OSError:
        return False
    return not is_gamedeck_data_path(path, home)


def final_dir(pipe, job) -> Path:
    """The folder of a fresh install job: kept in the job once chosen."""
    sid = job.get('source_id') or job['id']
    root = job.get('install_root') or None
    legacy = Path(pipe.installer.install_dir_for(sid, root) if root else pipe.installer.install_dir_for(sid))
    base = legacy.parent
    kept = str(job.get('install_folder') or '')
    store = getattr(pipe, 'store', None)
    if _plain(kept):
        if _chose_replace(job, kept) and job.get('replaced_folder_restored') and store is not None:
            _aside_again(pipe, job, base, kept)   # A retry after a failed overwrite moves the old folder aside again
        return base / kept
    title = readable_name(job.get('install_title') or job.get('title'))   # The game's name, not the release's
    if not title or legacy.exists() or store is None or not hasattr(store, 'mutate'):
        return legacy
    box = {}
    replace = _chose_replace(job, title) and (base / title).exists() and not _refused(pipe, base / title)

    def choose(rows):
        mine = next((row for row in rows if isinstance(row, dict) and row.get('id') == job['id']), None)
        if mine is None:
            return
        if _plain(mine.get('install_folder')):
            box['name'] = str(mine['install_folder']); return
        if replace and (base / title).exists():
            from .install_folder_replace import move_aside
            aside = move_aside(base, title, job['id'])
            mine.update(install_folder=title, replaced_aside=str(aside), replace_target_path=str(base / title))
            box['name'] = title; job.update(replaced_aside=str(aside), replace_target_path=str(base / title)); return
        # Broforce, uninstalled then installed again, went into « Broforce (2) » — the finished job of the
        # first installation still held the name. A finished job cannot run again: its name is held by its folder, if any.
        taken = {str(row.get('install_folder')).casefold() for row in rows
                 if isinstance(row, dict) and row is not mine and row.get('install_folder') and row.get('status') != 'installed'
                 and (row.get('install_root') or None) == root}
        for n in range(1, MAX_TRIES + 1):
            name = title if n == 1 else f'{title} ({n})'
            if _usable(base, name, pipe.home, taken):
                mine['install_folder'] = box['name'] = name
                return
    try:
        store.mutate(choose)
    except Exception:
        return legacy
    if not box.get('name'):
        return legacy
    job['install_folder'] = box['name']
    return base / box['name']


def fresh_folder(base, title, fallback, home) -> Path:
    """A folder for an install that is placed in one step (a single downloaded file): the game's name, numbered when
    taken, or ``fallback`` (its former name) when the title gives none. Nothing to keep: there is no resume after it."""
    base = Path(base)
    name = readable_name(title)
    if name:
        for n in range(1, MAX_TRIES + 1):
            candidate = name if n == 1 else f'{name} ({n})'
            if _usable(base, candidate, home, set()):
                return base / candidate
    return base / fallback


def _chose_replace(job, name) -> bool:
    """The player chose to overwrite this very folder (the choice names it: ``replace:<name>``)."""
    return bool(name) and str(job.get('folder_choice') or '') == f'replace:{name}'


def _library_rows(pipe):
    try:
        return pipe.installer.library.list()
    except Exception:
        return []


def _refused(pipe, path) -> str:
    from .install_folder_replace import replaceable
    return replaceable(path, _library_rows(pipe), getattr(pipe, 'home', None))


def _aside_again(pipe, job, base, name):
    if job.get('replaced_aside') or not (base / name).exists() or _refused(pipe, base / name):
        return
    from .install_folder_replace import move_aside
    aside = move_aside(base, name, job['id'])
    fields = {'replaced_aside': str(aside), 'replace_target_path': str(base / name), 'replaced_folder_restored': False}
    job.update(fields)
    try:
        pipe._patch(job['id'], **fields)
    except Exception:
        pass


def fresh_folder_for(base, title, fallback, home, choice='', library_rows=()):
    """``fresh_folder`` with the player's choice for a name that is taken: (folder, folder moved aside or None)."""
    from .install_folder_replace import move_aside, replaceable
    import uuid
    name = readable_name(title)
    base = Path(base)
    if name and str(choice or '') == f'replace:{name}' and (base / name).exists() and not replaceable(base / name, library_rows, home):
        return base / name, move_aside(base, name, uuid.uuid4().hex)
    return fresh_folder(base, title, fallback, home), None
