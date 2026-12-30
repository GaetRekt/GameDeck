from pathlib import Path

from .butlerd_common import ButlerdError
from .butlerd_paths import _loopback_endpoint, locate_butler
from .butlerd_session import ButlerdSession
from ..core.redaction import redact_text
from ..core.i18n import tr

class ItchService:
    def __init__(self,home,settings_dir,butler_path='',user_context=None):
        self.home=Path(home);self.settings_dir=Path(settings_dir);self.butler_path=locate_butler(self.home,butler_path);self.user=user_context
        self.db_path=self.settings_dir/'itch'/'butler.db';self.install_root=self.home/'Games'/'GameDeck'/'Itch'
    def status(self):
        if not self.butler_path:return {'ok':False,'error':tr('butler introuvable', 'butler not found'),'butler_path':''}
        try:
            with ButlerdSession(self.butler_path,self.db_path,timeout=8,user_context=self.user) as b:
                ver=b.call('Version.Get',{},timeout=5);profiles=b.call('Profile.List',{},timeout=5).get('profiles',[])
            return {'ok':True,'butler_path':self.butler_path,'version':ver.get('version'),'profiles':[{'id':p.get('id'),'user':(p.get('user') or {}).get('username')} for p in profiles]}
        except Exception as e:return {'ok':False,'error':redact_text(e),'butler_path':self.butler_path}
    def login_api_key(self,key):
        key=str(key or '').strip()
        if not key:return {'ok':False,'error':tr('Clé API itch.io vide', 'Empty itch.io API key')}
        try:
            with ButlerdSession(self.butler_path,self.db_path,timeout=15,user_context=self.user) as b:r=b.call('Profile.LoginWithAPIKey',{'apiKey':key},timeout=15)
            p=r.get('profile') or {};return {'ok':True,'profile':{'id':p.get('id'),'user':(p.get('user') or {}).get('username')}}
        except Exception as e:return {'ok':False,'error':redact_text(e)}
    def active_profile(self,b):
        profiles=b.call('Profile.List',{},timeout=5).get('profiles',[])
        if not profiles:raise ButlerdError(tr('Aucun profil itch.io mémorisé. Connexion à faire depuis la source.', 'No itch.io profile remembered. Sign in from the source.'))
        p=profiles[0];pid=int(p.get('id'))
        try:b.call('Profile.UseSavedLogin',{'profileId':pid},timeout=6)
        except Exception:pass
        return pid
    def search_owned(self,q):
        with ButlerdSession(self.butler_path,self.db_path,timeout=20,user_context=self.user) as b:
            pid=self.active_profile(b)
            r=b.call('Fetch.ProfileOwnedKeys',{'profileId':pid,'limit':200,'search':str(q or ''),'fresh':False},timeout=20)
        return r.get('items',[]),pid
    def get_game_and_upload(self,game_id):
        with ButlerdSession(self.butler_path,self.db_path,timeout=30,user_context=self.user) as b:
            self.active_profile(b)
            game=(b.call('Fetch.Game',{'gameId':int(game_id),'fresh':False},timeout=15).get('game') or {})
            ups=b.call('Fetch.GameUploads',{'gameId':int(game_id),'compatible':True,'fresh':False},timeout=20).get('uploads',[])
        return game,ups
    def install(self,game,upload):
        if self.user:self.user.ensure_dir(self.install_root)
        else:self.install_root.mkdir(parents=True,exist_ok=True)
        with ButlerdSession(self.butler_path,self.db_path,timeout=60,user_context=self.user) as b:
            self.active_profile(b)
            locs=b.call('Install.Locations.List',{},timeout=10).get('installLocations',[])
            loc=next((x for x in locs if Path(str(x.get('path','')))==self.install_root),None)
            if not loc:
                loc=(b.call('Install.Locations.Add',{'path':str(self.install_root)},timeout=10).get('installLocation') or {})
            q=b.call('Install.Queue',{'reason':'install','installLocationId':loc.get('id'),'game':game,'upload':upload,'queueDownload':True},timeout=30)
            # Explicitly selected upload avoids an upload-picker request. Other interactive prompts fail safely.
            perf=b.call('Install.Perform',{'id':q.get('id'),'stagingFolder':q.get('stagingFolder')},timeout=3600)
            cave=perf.get('caveId') or q.get('caveId');folder=q.get('installFolder')
        return {'cave_id':cave,'install_folder':folder,'queue':q}
    def uninstall(self,cave_id):
        with ButlerdSession(self.butler_path,self.db_path,timeout=120,user_context=self.user) as b:
            b.call('Uninstall.Perform',{'caveId':str(cave_id),'hard':False},timeout=120)
        return {'ok':True}
