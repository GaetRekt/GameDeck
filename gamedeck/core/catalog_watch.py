"""Persistent Steam-AppID availability watch for "Télécharger quand dispo"."""
from __future__ import annotations

import time
from .store import JsonStore
from .i18n import tr


class CatalogAvailabilityWatch:
    def __init__(self, path):
        self.store = JsonStore(path, {'items': []})

    @staticmethod
    def _appid(value):
        try: n = int(value or 0)
        except (TypeError, ValueError): n = 0
        return n if 0 < n < 0x80000000 else 0

    def _doc(self):
        doc = self.store.load()
        doc = doc if isinstance(doc, dict) else {'items': []}
        self._rows(doc)
        return doc

    def add(self, steam_appid, title=''):
        aid = self._appid(steam_appid)
        if not aid: return {'ok': False, 'error': tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
        now = int(time.time()); result = {}
        def mutate(doc):
            rows=self._rows(doc);found=next((row for row in rows if self._appid(row.get('steam_appid'))==aid),None)
            if found is None:
                found={'steam_appid':aid,'title':str(title or '').strip()[:240],'enabled':True,'created_at':now,'available':False,'catalog_id':'','matched_at':0,'notified':False};rows.append(found)
            else:
                found['enabled']=True
                if str(title or '').strip():found['title']=str(title).strip()[:240]
            result.update(found)
        self.store.mutate(mutate)
        return {'ok': True, 'item': dict(result)}

    def remove(self, steam_appid):
        aid=self._appid(steam_appid);removed=[0]
        def mutate(doc):
            rows=self._rows(doc)
            if isinstance(doc,dict):doc['items']=[x for x in rows if self._appid(x.get('steam_appid'))!=aid];removed[0]=len(rows)-len(doc['items'])
        self.store.mutate(mutate)
        return {'ok': True, 'removed': removed[0]}

    def refresh(self, catalog):
        # The catalogue is asked outside the store's lock; the rows change inside it, read again there: an alert added
        # or removed meanwhile stays as the player left it.
        found, rows = {}, self._doc()['items']
        for row in rows:
            aid = self._appid(row.get('steam_appid'))
            if row.get('enabled') and aid not in found:
                match = catalog.by_store_appid(aid) if catalog else None
                ok = bool(match and any(str(s.get('kind') or '') != 'metadata' for s in (match.get('sources') or [])))
                found[aid] = (ok, str(match.get('id') or '') if ok else '', str((match or {}).get('title') or '')[:240])
        if all(self._change(dict(row), found, 0) is None for row in rows): return []
        hits = []
        def apply(doc):
            for row in self._rows(doc):
                if self._change(row, found, int(time.time())): hits.append(dict(row))
        self.store.mutate(apply)
        return hits

    def _rows(self, doc):
        if not isinstance(doc, dict): return []
        doc['items'] = [x for x in (doc.get('items') or []) if isinstance(x, dict) and self._appid(x.get('steam_appid'))]
        return doc['items']

    def _change(self, row, found, now):
        """Applies what the catalogue says of one row: True when it became available (a hit), False when it no longer is,
        None when nothing changes."""
        aid = self._appid(row.get('steam_appid'))
        if not row.get('enabled') or aid not in found: return None
        available, cid, title = found[aid]
        if available and (not row.get('available') or str(row.get('catalog_id') or '') != cid):
            row.update({'available': True, 'catalog_id': cid, 'matched_at': now, 'notified': False, 'title': row.get('title') or title})
            return True
        if not available and row.get('available'):
            row.update({'available': False, 'catalog_id': '', 'notified': False}); return False
        return None

    def status(self, steam_appid=0, catalog=None):
        if catalog is not None: self.refresh(catalog)
        aid = self._appid(steam_appid); items = self._doc()['items']
        if aid:
            row = next((dict(x) for x in items if self._appid(x.get('steam_appid')) == aid), None)
            return {'ok': True, 'watching': bool(row and row.get('enabled')), 'item': row}
        return {'ok': True, 'items': [dict(x) for x in items if x.get('enabled')]}

    def consume_hits(self, catalog=None):
        if catalog is not None: self.refresh(catalog)
        hits, due = [], lambda row: row.get('enabled') and row.get('available') and not row.get('notified')
        def take(doc):   # read and marked under one lock: two callers never announce the same game twice
            for row in filter(due, self._rows(doc)): hits.append(dict(row)); row['notified'] = True
        if any(map(due, self._doc()['items'])): self.store.mutate(take)
        return {'ok': True, 'items': hits}
