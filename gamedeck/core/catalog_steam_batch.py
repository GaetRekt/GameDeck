"""Batch persistence for GameDeck-owned Steam shortcut AppIDs.

Bulk Steam projection may create thousands of shortcuts. Persisting each AppID with a
full catalog.json rewrite turns an O(N) Steam pass into O(N²)-like I/O. This mixin
commits a bounded mapping batch with one catalogue write while preserving the public
single-row setter for interactive operations.
"""
from .catalog_apart import apart
from .catalog_common import _locked
from .catalog_found import forget


class CatalogSteamBatchMixin:
    @apart(lambda mappings: [row.get('catalog_id') or row.get('id') or '' for row in mappings or [] if isinstance(row, dict)])
    @_locked
    def set_steam_appids_batch(self, mappings):
        rows=[]
        for raw in mappings or []:
            if not isinstance(raw,dict):continue
            cid=str(raw.get('catalog_id') or raw.get('id') or '').strip()
            try:aid=int(raw.get('steam_appid') or raw.get('app_id') or 0)
            except (TypeError,ValueError):aid=0
            if cid and aid:rows.append((cid,aid))
        if not rows:return {'ok':True,'updated':0,'missing':0,'ids':[]}
        d=self._doc();wanted=dict(rows);updated=[];missing=set(wanted)
        library_updates=[]
        for g in d.get('games',[]):
            cid=str(g.get('id') or '')
            if cid not in wanted:continue
            aid=wanted[cid];missing.discard(cid)
            if int(g.get('steam_appid') or 0)!=aid:
                g['steam_appid']=aid;updated.append(cid)
            if g.get('installed_game_id'):library_updates.append((str(g['installed_game_id']),cid,aid))
        if updated:self.store.save(d);forget(self,updated)   # What was kept beside for them is no longer the value
        # Library rows are few in the bulk-create path; keep them consistent without
        # coupling the large catalogue write to a second giant transaction.
        for gid,cid,aid in library_updates:
            try:self.library.merge(gid,{'steam_appid':aid,'catalog_id':cid})
            except Exception:pass
        return {'ok':not missing,'updated':len(updated),'missing':len(missing),'ids':updated,'missing_ids':sorted(missing)[:20]}

    @apart(lambda catalog_ids: catalog_ids or ())
    @_locked
    def clear_steam_appids_batch(self, catalog_ids):
        ids={str(x or '').strip() for x in (catalog_ids or []) if str(x or '').strip()}
        if not ids:return {'ok':True,'updated':0,'missing':0,'ids':[]}
        d=self._doc();updated=[];missing=set(ids)
        for g in d.get('games',[]):
            cid=str(g.get('id') or '')
            if cid not in ids:continue
            missing.discard(cid)
            if g.get('steam_appid') is not None:
                g['steam_appid']=None;updated.append(cid)
        if updated:self.store.save(d);forget(self,updated)
        return {'ok':not missing,'updated':len(updated),'missing':len(missing),'ids':updated,'missing_ids':sorted(missing)[:20]}
