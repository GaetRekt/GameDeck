from .source_identity import apply_installed_identity
from .update_origin import update_sources
import time

from .catalog_apart import apart
from .catalog_common import _locked, release_matches_game
from .versioning import newest_source
from .installation_presence import installation_presence
from .catalog_installs import record_presence   # What is seen of an adopted game's files is recorded in the library
from .catalog_found import forget
from .version_override import effective_game_version
from .runtime_metrics import observed, span


class CatalogRuntimeStateMixin:
    @apart(lambda catalog_id, *_: [catalog_id])
    @_locked
    def adopt(self,catalog_id,game,steam_appid):
        d=self._doc();found=None
        for g in d['games']:
            if g.get('id')!=catalog_id:continue
            g['installed']=True;g['installed_game_id']=game.get('id');g['installed_version']=effective_game_version(game) or None
            g['installed_source']=game.get('catalog_provider') or game.get('source');g['installed_source_id']=game.get('catalog_source_id');g['installed_origin_source']=game.get('origin_source')
            apply_installed_identity(g,game)
            g['steam_appid']=int(steam_appid);g['adopted_shortcut']=True;g['adopted_external']=bool(game.get('adopted_external'));g['steam_native_link']=bool(game.get('steam_native_link'))
            g['adopted_version_method']=game.get('adopted_version_method');found=g
            presence=installation_presence(game,home=getattr(self.library,'home',None));record_presence(self,game,presence);g['installation_state']=presence.get('installation_state');g['install_present']=presence.get('install_present');g['missing_since']=presence.get('missing_since') or 0
            self._project_update_state(g)
            break
        if not found:return {'ok':False,'error':'Catalog entry not found'}
        self.store.save(d);forget(self,[catalog_id]);return {'ok':True,'game':found}   # The Steam AppID written here is the value

    @apart(lambda catalog_id: [catalog_id])
    @_locked
    def detach_adopted(self,catalog_id):
        d=self._doc();found=None
        for g in d['games']:
            if g.get('id')!=catalog_id:continue
            g['installed']=False;g['installed_game_id']=None;g['installed_version']=None;g['installed_source']=None;g['installed_source_id']=None;g['installed_origin_source']=None
            apply_installed_identity(g,None)
            g['steam_appid']=None;g['adopted_shortcut']=False;g['adopted_external']=False;g['steam_native_link']=False;g['adopted_version_method']=None;g['installation_state']='not-installed';g['install_present']=False;g['missing_since']=0;g['update_available']=False;g['update_unknown_version']=False
            for k in ('update_version','update_provider','update_source_id','update_title'):g.pop(k,None)
            found=g;break
        if not found:return {'ok':False,'error':'Catalog entry not found'}
        self.store.save(d);forget(self,[catalog_id]);return {'ok':True,'game':found}   # The Steam AppID written here is the value

    def choose_source(self,catalog_id,provider=None,source_id=None):
        g=self.get(catalog_id)
        if not g:return None
        srcs=g.get('sources') or []
        if provider and source_id:
            wanted=str(source_id)
            x=next((s for s in srcs if s.get('provider')==provider and (str(s.get('id'))==wanted or wanted in {str(a) for a in (s.get('alias_source_ids') or [])})),None)
            if x:return x
        # A GameSourceHub row whose only links are hoster pages is kept as 'metadata'
        # (not installable automatically): never pick it by default when another works.
        ok=[s for s in srcs if str(s.get('kind') or '')!='metadata'] or srcs
        if provider:
            x=next((s for s in ok if s.get('provider')==provider),None) or next((s for s in srcs if s.get('provider')==provider),None)
            if x:return x
        return ok[0] if ok else None

    def update_source(self,catalog_id):
        g=self.get(catalog_id)
        if not g or not g.get('installed') or not g.get('installed_version'):return None
        return newest_source(update_sources(g),g.get('installed_version') or '')

    def updates(self, installed_ids=None):
        """``installed_ids``: the catalogue entries the library holds, when every installed game names its entry —
        the summary is then read from those rows alone (see catalog_update_rows.installed_rows)."""
        from .catalog_updates_preview import updates_preview
        return updates_preview(self, self._compute_updates if installed_ids is None else (lambda: self._compute_updates(installed_ids)))

    def _compute_updates(self, installed_ids=None):
        from .catalog_update_rows import compute_updates
        return compute_updates(self, installed_ids)

    @observed('catalog.session_event', memory=True)
    @_locked
    @observed('catalog.session_commit', memory=True)
    def session_event(self,app_id,running,cancelled=False):
        g=self.by_appid(app_id)
        if not g:return {'ok':False,'ignored':True,**({'state':'cancelled','seconds':0} if cancelled and not running else {})}
        cid=g['id'];now=time.time()
        if running:
            self._session_started.setdefault(cid,now);return {'ok':True,'state':'running'}
        if cancelled:
            self._session_started.pop(cid,None)
            return {'ok':True,'state':'cancelled','seconds':0}
        started=self._session_started.get(cid)
        if started is None:return {'ok':True,'state':'stopped','seconds':0}
        # The catalogue file is not written for a session — ten seconds on a large catalogue, when the player
        # comes back. The minutes are kept beside it and put in the game's row of the index (catalog_sessions).
        elapsed=max(0,int(now-started))
        from .catalog_sessions import record
        with span('catalog.session_save', memory=True):
            record(self,cid,g,played=elapsed,last_played=int(now))
        self._session_started.pop(cid,None)  # A failed write remains retryable.
        return {'ok':True,'state':'stopped','seconds':elapsed}

    @_locked
    def record_launch(self,catalog_id,ok):
        # A successful launch of a game with no failure streak changes nothing.
        # And a streak that starts, grows or ends is kept beside the catalogue, like a session.
        try:current=self.get(catalog_id)
        except Exception:current=None
        if current is None:return None
        try:failures=max(0,int(current.get('launch_failures') or 0))
        except (TypeError,ValueError,OverflowError):failures=0
        if ok and not failures:return current
        from .catalog_sessions import record
        current.update(record(self,catalog_id,current,launch_ok=bool(ok)))
        return current
