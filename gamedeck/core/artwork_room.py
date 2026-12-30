"""The images kept for the games of the catalogue stay within a bound.

Every picture a page had shown was kept for ever: 43 959 files and 5.1 GB on a console, of which 69 files were those of
the installed games; a fifth belonged to games the catalogue no longer has. The folder now keeps 2 GB.

Only a picture that comes back by itself may go: a file named by GameDeck for a game of the catalogue
(``catalog-gd-…-cover-….jpg``), downloaded from the address its name is made of. Never one of a game installed or present
in Steam, never a file something in the library points to, never a link, never one used in the last thirty days. The
games the catalogue no longer has go first, then the pictures unused for the longest time.

It is slow on purpose: nothing goes at the first pass, which only says what would; the next one is a day later, then a few
hundred files every ten minutes while some are left to remove, every hour otherwise, and only while no game runs and nothing
is being transferred. ``artwork-room.json`` keeps that, and
``"dry_run": true`` written in it makes every pass a count.
"""
import os
import re
import time
from pathlib import Path

from .store import JsonStore

MOST_BYTES = 2 * 1000 ** 3
RECENT_S = 30 * 86400
ANNOUNCED_S = 86400           # between the first count and the first removal
PASS_S = 3600
NEXT_S = 600                  # after a pass that removed some and left others to remove
PASS_FILES = 400
START_S = 20 * 60             # after the start of the plugin
OURS = re.compile(r'catalog-(gd-[0-9a-f]{16})-(?:cover|hero|logo|header|icon)-[0-9a-f]{10}\.(?:png|jpe?g|webp|img)')


def choose(files, known, kept_ids, kept_paths=(), now=0.0, most=MOST_BYTES):
    """The names to remove, first ones first, so that the folder holds ``most`` bytes. ``files``: (name, size, last used);
    ``known``: the games of the catalogue; ``kept_ids``: those installed or in Steam; ``kept_paths``: names in use."""
    total = sum(size for _, size, _ in files)
    if total <= most:
        return [], total
    gone, unused = [], []
    for name, size, used in files:
        match = OURS.fullmatch(name)
        if not match or match[1] in kept_ids or name in kept_paths or now - used < RECENT_S:
            continue
        (unused if match[1] in known else gone).append((used, name, size))
    out = []
    for used, name, size in sorted(gone) + sorted(unused):
        if total <= most:
            break
        out.append((name, size))
        total -= size
    return out, total


def _listed(root):
    out = []
    with os.scandir(root) as entries:
        for entry in entries:
            try:
                if entry.is_file(follow_symlinks=False):
                    st = entry.stat(follow_symlinks=False)
                    out.append((entry.name, st.st_size, max(st.st_mtime, st.st_atime)))
            except OSError:
                continue
    return out


def _of_the_catalogue(catalog):
    """(every game, those in Steam) from the index, or None: without it nothing is known, and nothing goes."""
    key = catalog._index_fresh()
    if not key:
        return None
    with catalog._index_connect() as con:
        con.execute('BEGIN')
        if con.execute("select value from meta where key='file_key'").fetchone()[0] != key:
            return None
        return ({row[0] for row in con.execute('select id from games')},
                {row[0] for row in con.execute('select distinct g.id from appid_map a join games g on g.ord=a.ord')})


def _of_the_library(library):
    """(the catalogue's identifiers, the names of the files) of what is installed."""
    ids, names = set(), set()
    for game in library.list():
        ids.update(str(game.get(field) or '') for field in ('id', 'catalog_id'))
        for value in (game.get('artwork_cache') or {}).values():
            if isinstance(value, str):
                names.add(Path(value).name)
    return ids, names


def one_pass(app, state, now):
    """Counts, removes a little when it may, and returns the state to keep."""
    root = app.artwork.root
    catalogue = _of_the_catalogue(app.catalog)
    if catalogue is None or not catalogue[0] or root.is_symlink():
        return {**state, 'checked_at': now}
    installed, names = _of_the_library(app.library)
    files = _listed(root)
    chosen, _ = choose(files, catalogue[0], installed | catalogue[1], names, now)
    held = sum(size for _, size, _ in files)
    state = {**state, 'checked_at': now, 'files': len(files), 'bytes': held, 'removable': len(chosen), 'removable_bytes': sum(size for _, size in chosen)}
    if not chosen:
        return state
    announced = float(state.get('announced_at') or 0)
    if not announced or state.get('dry_run') is True:
        if not announced or state.get('said') != len(chosen) // 1000:
            app.logs.add('info', f'images du catalogue : {len(files)} fichiers, {held // 10 ** 6} Mo ; {len(chosen)} pourraient partir ({state["removable_bytes"] // 10 ** 6} Mo), aucune retirée')
        return {**state, 'announced_at': announced or now, 'said': len(chosen) // 1000}
    if now - announced < ANNOUNCED_S:
        return state
    removed = freed = 0
    for name, size in chosen[:PASS_FILES]:
        try:
            os.unlink(root / name)
            removed, freed = removed + 1, freed + size
        except OSError:
            continue
    state.update(files=len(files) - removed, bytes=held - freed, removed_total=int(state.get('removed_total') or 0) + removed)
    app.logs.add('info', f'images du catalogue : {removed} retirées ({freed // 10 ** 6} Mo), {state["files"]} gardées ({state["bytes"] // 10 ** 6} Mo)')
    return state


def tick(app, clock=time.monotonic, now=time.time):
    """Called while the backend rests. A pass an hour, or ten minutes after one that left files to remove; the first one twenty
    minutes after the start."""
    at = clock()
    due = getattr(app, '_artwork_room_due', None)
    if due is None:
        app._artwork_room_due = at + START_S
        return False
    if at < due:
        return False
    app._artwork_room_due = at + PASS_S   # said before the pass: one that fails waits an hour too
    store = JsonStore(Path(app.settings_dir) / 'artwork-room.json', {})
    before = store.load()
    after = one_pass(app, before, int(now()))
    store.save(after)
    gone = int(after.get('removed_total') or 0) - int(before.get('removed_total') or 0)
    if 0 < gone < int(after.get('removable') or 0):
        app._artwork_room_due = at + NEXT_S
    return True


__all__ = ['MOST_BYTES', 'choose', 'one_pass', 'tick']
