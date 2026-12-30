"""Preserve legacy update ordering and source rules without retaining the rich catalogue."""
from .catalog_index_projection import reduce_index
from .catalog_installed_rows import installed_rows
from .catalog_sqlite import MISS
from .update_origin import update_sources
from .versioning import newest_source


def accept(out, game):
    installed=game.get('installed_version')
    if game.get('stale') or not game.get('installed') or not installed:return
    source=newest_source(update_sources(game),installed)
    if source:out.append({'catalog_id':game.get('id'),'title':game.get('title'),'installed_version':installed,
                          'version':source.get('version'),'provider':source.get('provider'),'source_id':source.get('id')})


def updates_of(rows):
    """The summary for rows already in memory — what the complete scan gives for the same document."""
    out=[]
    for row in rows:
        if isinstance(row,dict):accept(out,row)
    return out


def compute_updates(catalog, installed_ids=None):
    few=installed_rows(catalog,installed_ids)
    if few is not MISS:
        out=[]
        for row in few:accept(out,row)
        return out
    indexed=reduce_index(catalog, [], accept, project=False) if callable(getattr(catalog,'_index_fresh',None)) else MISS
    if indexed is not MISS:return indexed[1]
    # Never return a partial indexed result: unavailable/stale/corrupt indexes keep
    # the established JSON path and the complete result, even beyond cache budgets.
    out=[]
    for row in catalog._read_cache()['live']:accept(out,row)
    return out
