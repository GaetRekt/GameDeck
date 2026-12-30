"""Bounded selected-game snapshots and refresh; no whole-feed acquisition."""
import json
import time
from .gamesourcehub_release_list import release_list
from ..core.catalog_index_projection import reduce_index
from ..core.catalog_sqlite import MISS
from ..core.catalog_common import _jcopy
from ..core.source_identity import known_identity
from ..core.i18n import tr


def selected_rows(provider):
    cat=provider.catalog
    if cat is None:raise RuntimeError(tr('Catalogue Store indisponible', 'Store catalogue unavailable'))
    def accept(state, game):
        for row in game.get('sources') or []:
            if row.get('provider')!=provider.id:continue
            state['bytes']+=len(json.dumps(row,ensure_ascii=False).encode('utf-8','backslashreplace'))
            if len(state['rows'])>=50000 or state['bytes']>32*1024*1024:
                raise RuntimeError(tr('Sélection Store trop volumineuse ; données précédentes conservées', 'Store selection too large; previous data kept'))
            state['rows'].append(_jcopy(row))
    with cat.store.lock:
        state={'rows':[],'bytes':0}
        if reduce_index(cat,state,accept,project=False) is MISS:
            state={'rows':[],'bytes':0}
            for game in cat._read_cache()['rows']:accept(state,game)
        return state['rows']


def refresh_selected(provider, progress=None):
    grouped={}
    for row in selected_rows(provider):
        canonical=row.get('canonical_game_id')
        if not canonical:raise RuntimeError(tr('Identité Store manquante ; catalogue précédent conservé', 'Store identity missing; previous catalogue kept'))
        grouped.setdefault(canonical,[]).append(row)
    started=time.monotonic();fresh=[];checked=set();size=0
    for canonical,previous in grouped.items():
        stop=getattr(provider.catalog,'cancel_event',None)
        if stop and stop.is_set():raise RuntimeError(tr('Actualisation Store interrompue par arrêt du Catalogue', 'Store refresh interrupted by the Catalog shutting down'))
        if time.monotonic()-started>180:raise RuntimeError(tr('Délai des jeux sélectionnés dépassé ; données précédentes conservées', 'Selected games took too long; previous data kept'))
        title=previous[0].get('canonical_title') or previous[0].get('identity_title') or previous[0]['title']
        rows=release_list(provider,{'id':canonical,'title':title},previous)
        if rows is None or any(not known_identity(row.get('source_identity')) for row in rows):
            raise RuntimeError(tr('Contrat Store sélectionné indisponible ; données précédentes conservées', 'Selected Store contract unavailable; previous data kept'))
        # Reuse the normal persistence allowlist: no private unit reply or selection context.
        rows=[provider.catalog._source(row) for row in rows]
        size+=sum(len(json.dumps(row,ensure_ascii=False).encode('utf-8','backslashreplace')) for row in rows)
        if len(fresh)+len(rows)>50000 or size>32*1024*1024:
            raise RuntimeError(tr('Sélection Store trop volumineuse ; données précédentes conservées', 'Store selection too large; previous data kept'))
        fresh.extend(rows);checked.add(canonical)
        if progress:progress({'phase':'selected-games','items_done':len(checked),'items_total':len(grouped)})
    stop=getattr(provider.catalog,'cancel_event',None)
    if stop and stop.is_set():raise RuntimeError(tr('Actualisation Store interrompue par arrêt du Catalogue', 'Store refresh interrupted by the Catalog shutting down'))
    # Publish only a complete successful pass. Existing readers keep their own snapshot.
    with provider._row_cache_lock:
        provider._normalized_rows=fresh;provider._checked_canonical_ids=checked
    return fresh
