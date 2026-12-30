from .catalog_apart import apart
from .catalog_steam_binding import set_steam_binding
from .catalog_document_writes import CatalogDocumentWritesMixin
from .catalog_metadata_write_cache import retire_for_metadata_write
from .catalog_installs import change_in_place, told_installed
from .runtime_metrics import observed
from .catalog_common import _locked, _jcopy
from .catalog_metadata_coalesce import CatalogMetadataCoalesceMixin; from .i18n import tr

class CatalogMetadataMixin(CatalogMetadataCoalesceMixin,CatalogDocumentWritesMixin):
    @apart(lambda catalog_id, *_, **__: [catalog_id])
    @_locked
    def set_artwork(self,catalog_id,artwork,manual_kinds=None):
        """``manual_kinds``: images the user chose explicitly (game page). They are
        remembered in ``artwork_manual`` and never replaced by an automatic pass
        (bulk association, « Enrichir les AppID connus », Steam/IGDB fallbacks)."""
        artwork={k:v for k,v in (artwork or {}).items() if k in {'cover','hero','logo','header','icon'} and isinstance(v,str) and v.startswith('https://')}
        d=self._doc();found=None
        for g in d.get('games',[]):
            if g.get('id')==catalog_id:
                locked=set(g.get('artwork_manual') or [])
                if not manual_kinds and locked:
                    # Automatic caller: keep the user's own images untouched.
                    prev=dict(g.get('artwork') or {})
                    artwork={**artwork,**{k:prev[k] for k in locked if prev.get(k)}}
                g['artwork']=dict(artwork);found=g
                if manual_kinds:
                    g['artwork_manual']=sorted(set(g.get('artwork_manual') or [])|{k for k in manual_kinds if k in artwork})
                break
        if found is None:return None
        self.store.save(d)
        return found
    @apart(lambda catalog_id, *_: [catalog_id])
    @_locked
    def set_store_appid(self,catalog_id,app_id):
        d=self._doc();found=None
        for g in d['games']:
            if g.get('id')==catalog_id:g['store_appid']=int(app_id) if app_id else None;found=g
        if not found:return {'ok':False,'error':'Catalog entry not found'}
        merged=self._coalesce_external_duplicates(d) if app_id else {'merged':0,'migrations':{},'canonical_ids':[]}
        canonical=merged.get('migrations',{}).get(str(catalog_id),str(catalog_id))
        found=next((g for g in d['games'] if str(g.get('id') or '')==canonical),found)
        self.store.save(d)
        migration_error=self._remap_library_after_catalog(merged.get('migrations'))
        if migration_error:merged['library_migration_error']=migration_error
        return {'ok':True,'game':found,**merged}

    def _rebase_store_binding(self,g,new_store_appid):
        """Reset metadata tied to an old Steam binding while preserving source/user state."""
        try:old=int(g.get('store_appid') or 0);new=int(new_store_appid or 0)
        except (TypeError,ValueError):old,new=0,0
        if not old or not new or old==new:
            return g.get('enrichment')
        try:base=self._source_enrichment(g.get('sources') or [],g.get('source_title') or g.get('title') or '') or {}
        except Exception:base=self._source_enrichment_only(g.get('enrichment'))
        locked=set(g.get('artwork_manual') or [])
        g['artwork']={k:v for k,v in dict(g.get('artwork') or {}).items()
                      if k in locked or f'/apps/{old}/' not in str(v)}
        # SGDB identity may have been inferred from the wrong association; artwork explicitly
        # chosen by the user remains protected independently by artwork_manual.
        g.pop('sgdb_game_id',None)
        return base
    @apart(lambda catalog_id, *_, **__: [catalog_id])
    @_locked
    def set_enrichment(self,catalog_id,store_appid,metadata,artwork=None,override_manual_artwork=False):
        d=self._doc();found=None
        for g in d['games']:
            if g.get('id')==catalog_id:
                base=self._rebase_store_binding(g,store_appid)
                if override_manual_artwork:g.pop('artwork_manual',None)
                g['store_appid']=int(store_appid);g['enrichment']=self._merge_enrichment(base,metadata)
                official=str((metadata or {}).get('name') or '').strip()
                score=float((metadata or {}).get('match_score') or (1.0 if (metadata or {}).get('match_method')=='manual' else 0.0))
                if official and score >= 0.86:
                    g.setdefault('source_title',g.get('title'))
                    g['title']=official;g['title_origin']='steam'
                merged=dict(g.get('artwork') or {});locked=set(g.get('artwork_manual') or [])
                for k,v in (artwork or {}).items():
                    if k in locked and merged.get(k):continue  # Keep the user's own image
                    if v:merged[k]=v
                g['artwork']=merged;found=g
        if not found:return {'ok':False,'error':'Catalog entry not found'}
        merged=self._coalesce_external_duplicates(d)
        canonical=merged.get('migrations',{}).get(str(catalog_id),str(catalog_id))
        found=next((g for g in d['games'] if str(g.get('id') or '')==canonical),found)
        self.store.save(d)
        migration_error=self._remap_library_after_catalog(merged.get('migrations'))
        if migration_error:merged['library_migration_error']=migration_error
        return {'ok':True,'game':found,**merged}

    def _apply_metadata_patch(self,g,patch):
        """One game's patch applied to its row; whether it changed. Also used for a patch that waits to be written."""
        touched=False
        if patch.get('store_appid'):
            aid=int(patch['store_appid'])
            if g.get('store_appid')!=aid:
                g['enrichment']=self._rebase_store_binding(g,aid)
                g['store_appid']=aid;touched=True
        if patch.get('sgdb_game_id') not in (None,''):
            sg=str(patch.get('sgdb_game_id'))[:96]
            if str(g.get('sgdb_game_id') or '')!=sg:g['sgdb_game_id']=sg;touched=True
        metadata=patch.get('metadata')
        if isinstance(metadata,dict):
            merged_meta=self._merge_enrichment(g.get('enrichment'),metadata)
            if merged_meta!=g.get('enrichment'):g['enrichment']=merged_meta;touched=True
            official=str(metadata.get('name') or '').strip()
            score=float(metadata.get('match_score') or (1.0 if metadata.get('match_method')=='manual' else 0.0))
            if official and score>=.86:
                method=str(metadata.get('match_method') or '').casefold()
                origin='steam' if method in {'app_list_exact','existing_appid','auto','manual','steam','store','store_search'} else (method or 'steam')
                g.setdefault('source_title',g.get('title'));g['title']=official;g['title_origin']=origin
        artwork=patch.get('artwork')
        if isinstance(artwork,dict) and artwork:
            from .artwork_roles import apply_artwork_patch
            touched=apply_artwork_patch(g,patch) or touched
        mt=patch.get('matched_title')
        if isinstance(mt,dict):
            title=str(mt.get('title') or '').strip();score=float(mt.get('score') or 0)
            if title and score>=float(mt.get('min_score') or .90):
                g.setdefault('source_title',g.get('title'));g['title']=title;g['title_origin']=str(mt.get('origin') or 'external');g['title_match_score']=score;touched=True
        return touched

    @apart(lambda updates: list(updates or {}))
    @_locked
    @observed('catalog.metadata_write', memory=True)
    def apply_metadata_batch(self,updates):
        """Commit bounded metadata patches with one atomic catalogue write.
        Retire the previous rich cache, then reuse the independent committed
        document. Keep active snapshots, Steam deltas and metadata policies.
        """
        if not (updates:=_jcopy(dict(updates or {}))):return {'ok':True,'updated':0}
        retire_for_metadata_write(self)
        d=self._doc();by_id={str(g.get('id') or ''):g for g in d.get('games',[]) if isinstance(g,dict)};changed=0
        for cid,patches in updates.items():
            g=by_id.get(str(cid))
            if not g:continue
            touched=False  # a list: the patches of one game, in the order they were found
            for patch in (patches if isinstance(patches,list) else [patches]):touched=self._apply_metadata_patch(g,dict(patch or {})) or touched
            if touched:changed+=1
        merged={'merged':0,'migrations':{},'canonical_ids':[]}
        if changed:
            merged=self._coalesce_external_duplicates(d)
            self.store.save(d)
            self._seed_read_cache(d)  # The committed document, instead of parsing the same catalogue a second time
            migration_error=self._remap_library_after_catalog(merged.get('migrations'))
            if migration_error:merged['library_migration_error']=migration_error
        return {'ok':True,'updated':changed,**merged}

    @_locked
    def set_steam_appid(self,catalog_id,app_id):
        try:app_id=int(app_id)
        except (TypeError,ValueError,OverflowError):return {'ok':False,'error':tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
        return set_steam_binding(self,catalog_id,app_id,repair_library=True)

    @_locked
    def clear_steam_appid(self,catalog_id):
        return set_steam_binding(self,catalog_id,None)

    @_locked
    @observed('catalog.install_commit', memory=True)
    def mark_installed(self,catalog_id,game):
        says=told_installed(self,catalog_id,game)  # The row is brought to what the library says (catalog_installs)
        probe=self._unchanged_install_probe(catalog_id,says)  # Nothing to do when unchanged
        if probe is None:probe=change_in_place(self,catalog_id,says)  # its row of the index; None when the catalogue must be written
        if probe is not None:self._install_state_changed(probe,game);return probe
        found=self._mark_installed_in_document(catalog_id,_jcopy(dict(game)))
        if found:self._install_state_changed(_jcopy(found),game)
        return found

    def _install_state_changed(self,entry,game):
        """Let the app rewrite the Steam launcher of this entry (see GameDeckApp).
        Background installs (YSI, finalize, restore) used to leave the stub script in place
        until the game page happened to be open at completion: Steam's Jouer did nothing."""
        hook=getattr(self,'install_state_hook',None)
        if not hook:return
        try:hook(dict(entry),game)
        except Exception as exc:
            try:self.logs.add('error',f'catalog launcher restage {entry.get("id")}: {exc}')
            except Exception:pass

    @_locked
    def mark_uninstalled(self,catalog_id):
        """The game was removed from the library: its row follows, as for `reconcile` — in the index, in place.
        This is what a real uninstallation calls (`uninstall_catalog`), and it still read and wrote the whole
        catalogue: seen at the first real uninstallation watched on a console (2.6 s + 2.1 s)."""
        from .catalog_presence_write import reconcile_locked
        row=reconcile_locked(self,catalog_id)
        # The app rewrites the entry's Steam launcher — the « not installed » stub once the library forgot the game
        if row is not None:self._install_state_changed(row,self.library.get(row.get('installed_game_id')) if row.get('installed') else None)
        return row
