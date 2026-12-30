from .source_identity import apply_installed_identity
from .catalog_common import _locked
from .catalog_presence_write import absent, reconcile_locked
from .catalog_installs import behind, follow_library
from .version_override import effective_game_version
from .installation_presence import refresh_recorded_presence
class CatalogReadInstallMixin:
    _INSTALL_STATE_KEYS=('installed','installed_game_id','installed_version','installed_source','installed_source_id','installed_origin_source','installed_source_identity',
                         'adopted_shortcut','adopted_external','steam_native_link','adopted_version_method','installation_state','install_present','missing_since','update_available','update_unknown_version',
                         'update_version','update_provider','update_source_id','update_title','update_declined','installed_at')
    @classmethod
    def _apply_installed(cls,g,lib):
        apply_installed_identity(g,lib)
        if lib:
            g['installed']=True;g['installed_game_id']=lib.get('id');g['installed_version']=effective_game_version(lib);g['installed_source']=lib.get('catalog_provider') or lib.get('source');g['installed_source_id']=lib.get('catalog_source_id');g['installed_origin_source']=lib.get('origin_source');g['adopted_shortcut']=bool(lib.get('adopted_shortcut'));g['adopted_external']=bool(lib.get('adopted_external'));g['steam_native_link']=bool(lib.get('steam_native_link'));g['adopted_version_method']=lib.get('adopted_version_method')
            g['update_declined']=str(lib.get('update_declined') or '')[:120] or None;at=str(lib.get('installed_at') or '');g.update(installed_at=int(at)) if at.isdigit() else g.pop('installed_at',None);g['installation_state']=lib.get('installation_state') or 'unknown';g['install_present']=lib.get('install_present');g['missing_since']=lib.get('missing_since') or 0;profile=lib.get('onlinefix_profile');g['installed_account']=(str(profile.get('requires_account') or '') or ('steam' if profile.get('fix_missing') else '')) if isinstance(profile,dict) else ''   # « steam » = an Online-Fix edition without its fix
            if g['installed_account']=='epic':
                from .splitdeck_eos import qualified;g['installed_splitdeck_eos']=qualified(lib)   # Two on this console with SplitDeck (EOS Reimagined)
            else:g.pop('installed_splitdeck_eos',None)
            from .splitdeck_photon import qualified as photon   # Two on this console with SplitDeck's local Photon server
            if photon(lib):g['installed_splitdeck_photon']=True
            else:g.pop('installed_splitdeck_photon',None)
            if lib.get('delivered_edition') in ('gog','microsoft-store'):g['installed_edition']=lib['delivered_edition'];g['installed_edition_solo']=lib.get('multiplayer') is False
            else:g.pop('installed_edition',None);g.pop('installed_edition_solo',None)
            from .splitdeck_qualified import confirmed as two   # Confirmed by SplitDeck's players (qualified.json)
            if not g.get('installed_splitdeck_photon') and two(g.get('store_appid') or g.get('steam_appid'),lib.get('install_dir')):g['installed_splitdeck_two']=True
            else:g.pop('installed_splitdeck_two',None)
            from .splitdeck_qualified import more_than_two
            if more_than_two(g.get('store_appid') or g.get('steam_appid'),lib.get('install_dir')):g['installed_splitdeck_many']=True   # « à plusieurs »
            else:g.pop('installed_splitdeck_many',None)
        else:
            g['installed']=False;g['installed_game_id']=None;g['installed_version']=None;g['installed_source']=None;g['installed_source_id']=None;g['installed_origin_source']=None;g['adopted_shortcut']=False;g['adopted_external']=False;g['steam_native_link']=False;g['adopted_version_method']=None
            g['installation_state']='not-installed';g.pop('installed_at',None);g['install_present']=False;g['missing_since']=0;g['update_declined']=None;g.pop('installed_account',None);g.pop('installed_splitdeck_eos',None);g.pop('installed_splitdeck_photon',None);g.pop('installed_splitdeck_many',None);g.pop('installed_edition',None)
        cls._project_update_state(g)

    @classmethod
    def _install_state(cls,g):return tuple(g.get(k) for k in cls._INSTALL_STATE_KEYS)

    @staticmethod
    def _presence_fields(lib):
        """Presence part of _apply_installed, also emitted by the merge (else the first reconcile after each sync rewrote the catalogue)."""
        return {'steam_native_link':bool((lib or {}).get('steam_native_link')),'installation_state':(lib.get('installation_state') or 'unknown') if lib else 'not-installed','install_present':lib.get('install_present') if lib else False,'missing_since':(lib.get('missing_since') or 0) if lib else 0,
                'update_declined':(str(lib.get('update_declined') or '')[:120] or None) if lib else None}   # The update set aside, as _apply_installed reads it

    @staticmethod
    def _library_lookup(lib_rows):
        by_cat={};by_ref={};positions={id(x):i for i,x in enumerate(lib_rows)}
        for x in lib_rows:
            if x.get('catalog_id') and x['catalog_id'] not in by_cat:by_cat[x['catalog_id']]=x
            ref=(x.get('catalog_provider'),str(x.get('catalog_source_id')))
            if ref not in by_ref:by_ref[ref]=x
        def find(catalog_id,sources):
            hit=by_cat.get(catalog_id)
            if hit:return hit
            best=None;best_pos=None
            for s in sources:
                keys=[str(s.get('id') or ''),*[str(a or '') for a in (s.get('alias_source_ids') or [])]]
                for sid in keys:
                    if not sid:continue
                    x=by_ref.get((s.get('provider'),sid))
                    if x is not None:
                        pos=positions.get(id(x),0)
                        if best is None or pos<best_pos:best,best_pos=x,pos
            return best
        return find

    def _unchanged_install_probe(self,catalog_id,apply):
        """Project an install-state change on the indexed row; return it when nothing
        would change so callers skip the full catalog.json parse + rewrite (seconds at 16k+)."""
        try:current=self.get(catalog_id)
        except Exception:return None
        if not isinstance(current,dict):return None
        before=self._install_state(current)+(current.get('steam_appid'),);apply(current)
        return current if self._install_state(current)+(current.get('steam_appid'),)==before else None

    def reconcile(self,catalog_id):
        """``get_catalog_entry`` (polled by game pages): the no-change answer is a pure read,
        no wait on the store lock a sync can hold for tens of seconds; only a real change locks."""
        probe=self._unchanged_install_probe(catalog_id,lambda g:self._apply_installed(g,refresh_recorded_presence(self.library,self._library_for(catalog_id,g.get('sources') or []))))
        if probe is not None:return self._project_catalog_artwork(probe)
        if absent(self,catalog_id):return None   # Not a game of the catalogue: nothing to read, no lock to wait for
        return self._reconcile_locked(catalog_id)

    @_locked
    def _reconcile_locked(self,catalog_id):
        return reconcile_locked(self,catalog_id)

    def reconcile_all(self):
        """Every game, with the installed state the library says. Nothing behind is a pure read (the start-up
        self-heal runs this twice). The catalogue file is not written — what the service keeps of an earlier
        reading (the index, a parsed catalogue) is what can be behind the library, and is corrected."""
        try:
            if not behind(self)[1]:return [dict(g) for g in self._read_cache()['rows']]
        except (KeyError,TypeError,AttributeError):pass
        return self._reconcile_all_locked()

    @_locked
    def _reconcile_all_locked(self):
        follow_library(self);return [dict(g) for g in self._read_cache()['rows']]
