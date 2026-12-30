"""What a catalogue entry had learned, kept while its source is away.

A synchronisation removes at once every game its sources no longer list. Switch a source off, then on again, and
its games come back as new entries: without the official title found for them, without their SteamGridDB match,
without the link to their Steam shortcut, without their play time. Measured on a console: 13 524 entries lost their Steam link, 751 their official title, and about 1 750
entries that their official title had merged were separate again.

The small things an entry had learned are therefore kept in a side file when the entry is removed, and offered to
the next synchronisations as that entry's previous state. An entry that comes back takes them and leaves the file;
one that stays away is forgotten after three months. Descriptions and artwork are not kept: they are fetched again.
"""
import json
import time

from .atomic_io import atomic_read_text, atomic_write_text
from .catalog_common import stable_catalog_id

KEEP = ('title', 'source_title', 'title_origin', 'title_match_score', 'sgdb_game_id', 'steam_appid', 'store_appid', 'artwork_manual',
        'playtime_seconds', 'last_played', 'retired_catalog_ids', 'retired_steam_appids', 'retired_store_appids', 'created_at')
WORTH = ('title_origin', 'source_title', 'sgdb_game_id', 'steam_appid', 'artwork_manual', 'playtime_seconds', 'last_played')
MAX_AGE, MAX_ROWS, MAX_BYTES = 90 * 86400, 60_000, 64 * 1024 * 1024


def _path(catalog):
    return catalog.store.path.with_name('catalog-memory.json')


def _load(catalog):
    try:
        doc = json.loads(atomic_read_text(_path(catalog), max_bytes=MAX_BYTES))
    except (OSError, ValueError):
        return {}
    rows = doc.get('games') if isinstance(doc, dict) and doc.get('schema') == 1 else None
    return {str(k): v for k, v in rows.items() if isinstance(v, dict)} if isinstance(rows, dict) else {}


def _save(catalog, rows):
    atomic_write_text(_path(catalog), json.dumps({'schema': 1, 'games': rows}, ensure_ascii=False, separators=(',', ':')))


def recall(catalog, previous, groups=None):
    """The previous catalogue the merge starts from, with the remembered entries that this synchronisation brings
    back added to it. `groups`: the identities the sources list now — only an entry among them is recalled, so that
    nothing remembered passes through the catalogue just to be removed again.

    `previous` unchanged (possibly None: the merge then reads the file itself) when nothing comes back."""
    try:
        rows = _load(catalog)
        coming = {stable_catalog_id(ident) for ident in groups or ()} & set(rows)
        if not coming:
            return previous
        old = previous if isinstance(previous, dict) else catalog._doc()
        games = old.get('games') or []
        known = {str(g.get('id') or '') for g in games}
        extra = [{'id': gid, **{k: rows[gid][k] for k in KEEP if rows[gid].get(k) not in (None, '', [])}, 'sources': [], 'source_count': 0, 'stale': True, 'recalled': True}
                 for gid in sorted(coming) if gid not in known]
        return {**old, 'games': [*games, *extra]} if extra else previous
    except Exception:  # Memory is a convenience: a synchronisation never fails on it.
        return previous


def remember(catalog, doc, pruned, removed, local_only, now=None):
    """After the purge: note what the removed entries had learned, forget those that are back. Returns the purge's
    own result, without the entries that were only passing through from memory."""
    try:
        now = int(now if now is not None else time.time())
        rows = before = _load(catalog)
        rows = dict(rows)
        gone = set(removed)
        present = {str(g.get('id') or '') for g in pruned.get('games') or []}
        passing = set()
        for game in (doc or {}).get('games') or []:
            gid = str(game.get('id') or '')
            if gid not in gone:
                continue
            if game.get('recalled'):
                passing.add(gid)
                continue
            if any(game.get(k) not in (None, '', [], 0) for k in WORTH):
                rows[gid] = {**{k: game[k] for k in KEEP if game.get(k) not in (None, '', [])}, 'at': now}
        rows = {gid: row for gid, row in rows.items() if gid not in present and now - int(row.get('at') or 0) <= MAX_AGE}
        if len(rows) > MAX_ROWS:
            rows = dict(sorted(rows.items(), key=lambda item: -int(item[1].get('at') or 0))[:MAX_ROWS])
        if rows != before:
            _save(catalog, rows)
        return pruned, [gid for gid in removed if gid not in passing], local_only
    except Exception:
        return pruned, removed, local_only
