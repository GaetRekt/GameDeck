"""Page rich library rows from a fresh index without retaining the full catalogue."""
import json
import copy
from .catalog_sqlite import MISS, _SQLITE_ERROR, INDEX_SCHEMA
from .versioning import version_key
from .library_query_projection import order_rank, project_row, sort_key
from .runtime_metrics import count, span


def query_indexed(manager, q, filters, sort, descending, cap, start, with_total, prefs):
    catalog = manager.catalog
    if not hasattr(manager.library, 'list') or not all(hasattr(catalog, name) for name in ('_index_fresh', '_index_connect', '_library_lookup', '_apply_installed')):
        return MISS
    key = catalog._index_fresh()
    if not key: return MISS
    selections = manager._pages._selections
    selection_args = (q, filters, sort, descending, prefs)
    identity = selections.identity(manager, selection_args)
    lib_rows = list(manager.library.list())
    if identity != selections.identity(manager, selection_args): identity = None
    lib_get = {row.get('id'): row for row in lib_rows}.get
    find = catalog._library_lookup(lib_rows)
    cached = getattr(catalog, '_rc', None)
    resident = cached.get('rows') if isinstance(cached, dict) and '-'.join(map(str, cached.get('key') or ())) == key else None
    def project(raw):
        e = dict(raw) if isinstance(raw, dict) else json.loads(raw)
        if not isinstance(e, dict): raise ValueError('Invalid index row')
        catalog._apply_installed(e, find(e.get('id'), e.get('sources') or []))
        return e, project_row(e, prefs, q, filters, lib_get)
    try:
        with catalog._index_connect() as con:
            con.execute('BEGIN')  # validate a consistent index even on a selection hit
            meta = dict(con.execute("select key,value from meta where key in ('file_key','schema')"))
            if meta.get('file_key') != key or meta.get('schema') != INDEX_SCHEMA: return MISS
            plan = selections.get(identity) if identity is not None and identity[0] == key else None
            if plan is None:
                candidates, categories = [], set()
                with span('library.resident_scan' if resident is not None else 'library.index_scan'):
                    entries = enumerate(resident) if resident is not None else con.execute('select ord,json from games order by ord')
                    scanned = 0
                    for ordinal, raw in entries:
                        e, row = project(raw)
                        scanned += 1
                        pref = prefs.get(str(e.get('id') or ''))
                        if isinstance(pref, dict) and str(pref.get('category') or '').strip():
                            categories.add(str(pref['category']).strip())
                        if row is not None:
                            candidates.append((ordinal, sort_key(sort, row), version_key(row.get('installed_version')) is None, order_rank(row)))
                    count('library.rows_scanned', scanned)
                    candidates.sort(key=lambda x: x[1], reverse=bool(descending))
                    if sort == 'version': candidates.sort(key=lambda x: x[2])
                    candidates.sort(key=lambda x: x[3])   # Installed first, parasite titles last, in both directions
                plan = ([row[0] for row in candidates], sorted(categories, key=str.casefold))
            ordinals, categories = plan
            page = []
            for ordinal in ordinals[start:start+cap]:
                found = (copy.deepcopy(resident[ordinal]),) if resident is not None else con.execute('select json from games where ord=?', (ordinal,)).fetchone()
                if found is None:
                    selections.discard(identity); return MISS
                _, row = project(found[0])
                if row is None:
                    selections.discard(identity); return MISS
                page.append(row)
            if identity is not None and identity[0] == key and identity == selections.identity(manager, selection_args) and selections._entries.get(identity) is None:
                selections.put(identity, ordinals, categories)
        count('library.rows_retained', len(page))
        catalog.release_idle_cache()
        return {'ok':True,'items':page,'total':len(ordinals),'offset':start,'limit':cap,
                'categories':list(categories)} if with_total else page
    except (ValueError, OSError, _SQLITE_ERROR):
        selections.discard(identity)
        count('library.index_fallback')
        return MISS
