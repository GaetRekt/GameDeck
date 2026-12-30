"""A reading of the index that the catalogue was replaced under is asked again, not answered from the whole file."""
import copy
import functools


def steady(owner, read, before=None):
    """`read()`, asked again when it found no answer (MISS) because the catalogue was replaced under it and the new one
    has its index. The service of a large catalogue parses the whole of it otherwise. `before`: called before each
    new question."""
    from .catalog_sqlite import MISS
    found = read()
    for _ in range(3):
        if found is not MISS or getattr(owner, '_apart', None) is None or not owner._index_fresh():break
        if before is not None:before()
        found = read()
    return found


def steadily(read):
    """Above a reading of the index: `steady`."""
    @functools.wraps(read)
    def wrapper(owner):return steady(owner, lambda: read(owner))
    return wrapper


def filled(read):
    """Above a reading that fills `state` (a list or a dictionary) as it goes: it starts again as it was given."""
    @functools.wraps(read)
    def wrapper(owner, state, accept, **how):
        if getattr(owner, '_apart', None) is None:return read(owner, state, accept, **how)
        given = copy.deepcopy(state)
        def again():
            state.clear()
            (state.extend if isinstance(state, list) else state.update)(copy.deepcopy(given))
        return steady(owner, lambda: read(owner, state, accept, **how), again)
    return wrapper


def picked(owner, keep, include_stale=True):
    """What `keep(game)` gives for each game, in order, None left out: every game is looked at, from the index, and
    none is held. For whoever wants something of all of them (`CatalogService.list` copies them all)."""
    from .catalog_index_projection import reduce_index
    from .catalog_sqlite import MISS
    def accept(out, game):
        if (include_stale or not game.get('stale')) and (made := keep(game)) is not None:out.append(made)
    found = reduce_index(owner, [], accept)
    if found is not MISS:return found[1]
    out = []
    for game in owner._read_cache()['rows']:accept(out, game)
    return out
