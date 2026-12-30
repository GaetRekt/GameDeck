"""Bounded Discovery suggestions for Steam; never synthesize installable sources."""
from .gsh_pc_local_search import qualify_local,gsh_hit
from .catalog_title_index import compared, compared_form, held_by_title
from .steam_native_match import match_catalog
from .gsh_discovery import discovery_candidates
from .gsh_discovery_client import query_pc_discovery as query_discovery
from .runtime_metrics import count, span


_LITTLE = frozenset('the of and a an to in on for de la le les du des et un une'.split())


def _words_held(query, rows):
    """« lofi hip hop » gave Hoppy Hop, Lies of P, Loop Hero, Sofie: The Echoes, Block Shop. A
    search of several words keeps a title that holds it, or each of its words as the start of a word of the title
    (« assassins creed » holds Assassin's Creed II, « half life » Half-Life 2). One word keeps the fuzzy search."""
    words = [w for w in compared_form(query).split() if len(w) > 1 and w not in _LITTLE]
    if len(words) < 2:return rows
    def held(row):
        for title in compared(row) or []:
            parts = title.split()
            joined = [''.join(parts[i:]) for i in range(len(parts))]
            if compared_form(query) in title or all(any(j.startswith(w) for j in joined) for w in words):return True
        return False
    return [row for row in rows if held(row)]


def _relevant(rows, query, limit):
    rows = _words_held(query, rows)
    # An exact title should not be buried among unrelated weak fuzzy matches. Keep
    # the existing fuzzy fallback when no exact title was actually found.
    exact = compared_form(query)
    if exact and any(compared_form(row.get('title')) == exact for row in rows):
        rows = [row for row in rows if compared_form(row.get('title')) == exact
                or float(row.get('score') or 0) >= .9]
    return rows[:limit]


def steam_search_suggestions(app, query, limit, local):
    query = str(query or '').strip()[:100]
    try:limit = max(1,min(12,int(limit or 8)))
    except (TypeError,ValueError,OverflowError):limit = 8
    try:
        if len(query)>=2 and discovery_candidates(app):local=qualify_local(app,local,query_discovery)
    except Exception:
        count('steam.search.discovery_unavailable');return _relevant([row for row in local if not gsh_hit(row)],query,limit)
    if len(query) < 2 or any(float(row.get('score') or 0) >= .92 for row in local):
        return _relevant(local,query,limit)
    try:
        if not discovery_candidates(app):return _relevant(local,query,limit)
        with span('steam.search.discovery'):
            reply = query_discovery(app,'games',{'search':query,'limit':limit,'page':0})
        if not reply.get('ok'):return _relevant(local,query,limit)
        cards = [row for row in reply.get('items') or [] if isinstance(row,dict)
                 and row.get('id') and row.get('title') and not row.get('identity_unreliable')
                 and int(row.get('source_count') or 0) > 0][:36]
        scored = match_catalog(cards,query,0,limit).get('suggestions') or []
        originals = {row['id']:row for row in cards}
        remote = []
        for match in scored:
            row = originals.get(match['id'])
            score = float(match.get('score') or 0)
            # Reduced to ASCII, a search with no Latin letter was « held » by every title — each got 0.94.
            if held_by_title(compared_form(query),row['title']):score = max(score,.94)
            if score < .55:continue
            remote.append({**row,'score':score,'discovery_only':True,'sources':[],
                           'installed':False,'steam_appid':None})
        count('steam.search.discovery_rows',len(remote))
        # A game the catalogue has is suggested as that game — installable — whatever the service scores it.
        # What is typed in fewer than five letters gave the service's row 0.94 and the catalogue's own a fuzzy
        # score: the card was replaced by a row with no source (« dark », « 东方 »). It takes the better score.
        ident_of = lambda row: row.get('store_appid') or row.get('id')
        best = {}
        for row in remote:best[ident_of(row)] = max(best.get(ident_of(row),0.0),row['score'])
        mine = {ident_of(row) for row in local}
        local = [{**row,'score':max(float(row.get('score') or 0),best.get(ident_of(row),0.0))} for row in local]
        remote = [row for row in remote if ident_of(row) not in mine]
        result,ids,titles = [],set(),set()
        for row in sorted([*local,*remote],key=lambda row:(-float(row.get('score') or 0),bool(row.get('discovery_only')))):
            ident = row.get('store_appid') or row.get('id')
            title = compared_form(row.get('title'))  # Two titles with no Latin letter were one title, the empty one
            if ident in ids or (title and title in titles):continue
            if float(row.get('score') or 0) <= 0:continue  # nothing in common with what is searched (titles of another script)
            ids.add(ident);titles.add(title);result.append(row)
            if len(result) >= limit:break
        return _relevant(result,query,limit)
    except Exception:
        # Optional service failure never breaks Steam search or exposes an endpoint/token.
        count('steam.search.discovery_unavailable')
        return _relevant(local,query,limit)
