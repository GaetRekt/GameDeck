from pathlib import Path
import asyncio, hashlib, re
from .base import Provider
from ..core.installer_discovery import InstallerDiscoveryMixin
from ..core.installer_shared import SKIP_NAMES
from ..core.textsafe import readable, stable_bytes

ALLOWED={'.appimage','.sh','.run','.exe'}
MAX_GAMES=500
# « Game v1.2.3 », « Game - 1.2 », « Game_1.0.4 », « Game (Build 1234) »
_VERSION_TAIL=re.compile(r'[\s._-]*(?:\(|\[)?\s*(?:v|ver\.?|version|build)?\s*(\d+(?:\.\d+)+|\d{3,})\s*(?:\)|\])?\s*$',re.I)
# Typical sub-folders INSIDE one game: never mistaken for separate games of a collection.
_GAME_INTERNALS={'bin','bin32','bin64','binaries','x64','x86','win64','win32','engine','tools','redist','_commonredist',
                 'commonredist','support','__support','directx','dotnet','data','game','content','plugins','mods','launcher',
                 'lib','lib32','lib64','system','system32','shipping','releases','release','prerequisites','extras','soundtrack'}
_BRACKETS=re.compile(r'\s*[\[(][^\])]*[\])]\s*')


class _Ranker(InstallerDiscoveryMixin):
    """Reuse the installer's human-like executable ranking (game-named first, helpers last)."""


def split_title_version(name):
    """Folder name → (title, version). « Hollow Knight v1.5.78 [GOG] » → (« Hollow Knight », « 1.5.78 »)."""
    raw=str(name or '').strip()
    base=_BRACKETS.sub(' ',raw).strip() or raw
    m=_VERSION_TAIL.search(base)
    version=''
    if m and m.start()>0:
        version=m.group(1);base=base[:m.start()]
    title=re.sub(r'[\s._-]+$','',base).replace('_',' ').strip()
    return (title or raw),version


class LocalFolderProvider(Provider):
    """One catalogue entry per game: each sub-folder of the source is a game, named after the
    folder, launched with its best executable (installer ranking: no uninstaller, redist or
    crash handler). Executables lying directly in the source folder stay individual games.
    Earlier builds listed EVERY .exe/.sh as a separate game named after the file
    (« start », « unins000 », « vcredist_x64 »…)."""
    def __init__(self,cfg,storage=None):
        self.id=cfg['id']; self.name=cfg.get('name',self.id); self.path=Path(cfg['path']).expanduser()
        self.enabled=cfg.get('enabled',True); self._map={}; self.storage=storage
    def describe(self):
        return {'id':self.id,'name':self.name,'enabled':self.enabled,'path':str(self.path),'type':'localfolder'}

    def _row(self,exe,title,version,folder=None):
        gid=hashlib.sha1(stable_bytes(exe)).hexdigest()[:16]  # same id as before for the same executable
        runner='wine' if exe.suffix.lower()=='.exe' else 'native'
        row={'provider':self.id,'id':gid,'title':title,'version':version or 'local','runner':runner,
             'kind':'local','executable':str(exe),'path':str(exe)}
        if folder is not None:row['install_dir']=str(folder)
        return row

    def _best(self,folder):
        try:cands=_Ranker()._candidates(folder)
        except OSError:return None
        cands=[p for p in cands if p.suffix.lower() in ALLOWED or not p.suffix]
        return cands[0] if cands else None

    def _game_folders(self,root):
        """Sub-folders that are games; a folder without its own executable near the top but
        with several game sub-folders (e.g. « GOG/ », « Windows/ ») is treated as a collection."""
        out=[]
        try:children=sorted((p for p in root.iterdir() if p.is_dir() and not p.is_symlink() and not p.name.startswith('.')),key=lambda p:p.name.casefold())
        except OSError:return out
        for d in children:
            try:top=[p for p in d.iterdir() if p.is_file() and p.suffix.lower() in ALLOWED and not any(x in p.name.lower() for x in SKIP_NAMES)]
            except OSError:top=[]
            if not top:
                try:subs=[s for s in d.iterdir() if s.is_dir() and not s.is_symlink() and s.name.casefold() not in _GAME_INTERNALS]
                except OSError:subs=[]
                games=[s for s in subs if self._best(s) is not None]
                if len(games)>=2:
                    out.extend(sorted(games,key=lambda p:p.name.casefold()));continue
            out.append(d)
        return out

    def _scan(self):
        self._map={}; out=[]
        if self.storage is not None and not self.storage.external_path_available(self.path): return out
        if not self.path.exists() or not self.path.is_dir(): return out
        from ..core.user_context import active
        ctx=active()
        if ctx is not None and ctx.path_error(self.path): return out  # root backend: never list system trees
        try:loose=sorted(p for p in self.path.iterdir() if p.is_file() and p.suffix.lower() in ALLOWED)
        except OSError:loose=[]
        for p in loose:
            if len(out)>=MAX_GAMES:break
            if any(x in p.name.lower() for x in SKIP_NAMES):continue
            title,version=split_title_version(readable(p.stem))
            row=self._row(p,title,version);self._map[row['id']]=row;out.append(row)
        for folder in self._game_folders(self.path):
            if len(out)>=MAX_GAMES:break
            exe=self._best(folder)
            if exe is None:continue
            title,version=split_title_version(readable(folder.name))  # a name in an older encoding stays readable
            row=self._row(exe,title,version,folder);self._map[row['id']]=row;out.append(row)
        return out
    async def search(self,q):
        q=(q or '').lower().strip(); rows=await asyncio.to_thread(self._scan)
        return [r for r in rows if not q or q in r['title'].lower()]
    async def resolve(self,gid):
        if gid not in self._map:self._scan()
        x=self._map.get(gid)
        if not x:return None
        return {'provider':self.id,'id':gid,'title':x['title'],'kind':'local','executable':x['executable'],
                'runner':x['runner'],'version':x.get('version') or 'local'}
