"""Where the platform of an update is asked to its source (core/update_platform says why).

The catalogue does not know what a release's files are for; the list of the game's versions, read at their source,
does, and what it says is remembered. It is read here in two places:
- when an update is asked for a release nothing is known of, before anything is resolved or downloaded;
- when the list of offered updates holds a release that may be for another system than the game's — the catalogue
  lists such a system for it. The list is then given once those releases were asked, at most a few at a time and
  each one once per session.
"""
import asyncio

from ..core import release_platform_memory as memory
from ..core.update_platform import installed_platforms, listed_systems, platform_change_error, release_platforms

READS = 4
WAIT = 25.0


async def _game(owner, entry):
    gid = entry.get('installed_game_id')
    return (await asyncio.to_thread(owner.library.get, gid) if gid else None) or {}


async def _ask(owner, catalog_id):
    """Read the game's releases at their source; what each one's files are for is remembered on the way."""
    try:
        await asyncio.wait_for(owner.catalog_release_choices(catalog_id), WAIT)
    except Exception:
        pass  # A source that does not answer teaches nothing: the release stays a candidate.


async def _refresh(owner, catalog_id):
    """The entry says again whether it has an update, and the kept summary is forgotten."""
    try:
        await asyncio.to_thread(owner.catalog.reconcile, catalog_id)
        owner.catalog._updates_preview = None
    except Exception:
        pass


async def platform_refusal(owner, catalog_id, entry, source, game=None):
    """None, or the refusal of an update whose release is for another system than the installed game's."""
    installed = installed_platforms(entry, game or await _game(owner, entry))
    if not installed:
        return None
    memory.remember_if_unknown(entry.get('installed_source'), entry.get('installed_source_id'), installed)
    if not release_platforms(source):
        await _ask(owner, catalog_id)
    refused = platform_change_error(source, installed)
    if refused:
        await _refresh(owner, catalog_id)
    return refused


async def confirmed_updates(owner):
    """The offered updates, once those that may be for another system were asked to their source."""
    rows = await asyncio.to_thread(owner.catalog_updates)
    asked = owner.__dict__.setdefault('_update_platforms_asked', set())
    doubtful = []
    for row in rows if isinstance(rows, list) else []:
        key = tuple(str(row.get(name) or '') for name in ('catalog_id', 'provider', 'source_id')) if isinstance(row, dict) else ('',)
        if not key[0] or key in asked or len(doubtful) >= READS:
            continue
        entry = await asyncio.to_thread(owner.catalog.get, key[0]) or {}
        installed = installed_platforms(entry, await _game(owner, entry))
        source = next((s for s in entry.get('sources') or [] if isinstance(s, dict)
                       and str(s.get('provider') or '') == key[1] and str(s.get('id') or '') == key[2]), None)
        if not installed or source is None or release_platforms(source) or not listed_systems(source) - installed:
            continue
        asked.add(key)
        memory.remember_if_unknown(entry.get('installed_source'), entry.get('installed_source_id'), installed)
        doubtful.append(key[0])
    if not doubtful:
        return rows
    await asyncio.gather(*(_ask(owner, cid) for cid in doubtful))
    for cid in doubtful:
        await _refresh(owner, cid)
    return await asyncio.to_thread(owner.catalog_updates)
