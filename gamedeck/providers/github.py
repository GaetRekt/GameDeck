import asyncio
import platform
import re
import time
from urllib.parse import urlparse, quote

from .base import Provider
from ..core.i18n import tr


def _releases(owner, repo, per_page):
    """The releases through core/github_releases (conditional requests, pause on a spent quota, the pages meanwhile)."""
    from ..core.github_releases import releases
    return releases(owner, repo, per_page)

# Directly installable release assets. Archives are deliberately excluded here:
# GameDeck only advertises artifacts its HTTP installer can finish unattended.
INSTALLABLE=(".appimage",".run",".sh",".exe",".x86_64",".x86")


def _asset_supported(name, host_arch=None):
    """Reject assets that are clearly for another desktop OS/CPU.

    Generic filenames stay eligible. This is deliberately conservative: we only
    filter explicit incompatible tokens, so unusual upstream naming does not make
    an otherwise usable release disappear.
    """
    low=str(name or '').casefold()
    def has(alias):
        # Treat dash/dot/underscore as token separators, but keep aliases such as
        # x86_64 recognizable across x86-64/x86_64 naming styles.
        pat=re.escape(alias).replace(r'\_',r'[-_.]?')
        return re.search(r'(?<![a-z0-9])'+pat+r'(?![a-z0-9])',low) is not None
    if any(has(x) for x in ('macos','darwin','osx')):return False
    arch=(host_arch or platform.machine() or '').casefold()
    if arch in {'x86_64','amd64'}:
        if any(has(x) for x in ('arm64','aarch64','armv7','armv7l','armhf','arm32')):return False
    elif arch in {'aarch64','arm64'}:
        if any(has(x) for x in ('x86_64','amd64','x64','i386','i486','i586','i686')):return False
    return True


def _slot(name, tag):
    low=name.lower()
    base=low
    # Remove the version only as a whole token: a short tag such as "1" or "2"
    # used to delete every such digit ("game-x11-1.exe" -> "game-x-.exe") and a
    # tag embedded in the name could make two releases map to different ids.
    for x in sorted({str(tag or '').lower(),str(tag or '').lower().lstrip('v')},key=len,reverse=True):
        if x:base=re.sub(r'(?<![a-z0-9])v?'+re.escape(x)+r'(?![a-z0-9])','',base)
    base=re.sub(r'[^a-z0-9]+','-',base).strip('-')
    # Keep enough of the name to distinguish portable/server/client variants,
    # while stripping version churn so updates target the same GameDeck id.
    return (base or re.sub(r'[^a-z0-9]+','-',low).strip('-'))[:80]


class GitHubReleaseProvider(Provider):
    def __init__(self,cfg):
        self.id=cfg['id'];self.name=cfg.get('name',self.id);self.url=str(cfg.get('url') or '').rstrip('/')
        self.enabled=cfg.get('enabled',True);self._items={};self._fetched=0;self._empty_answers=0
        u=urlparse(self.url);parts=[p for p in u.path.split('/') if p]
        if u.scheme!='https' or u.netloc.lower() not in {'github.com','www.github.com'} or len(parts)<2:
            raise ValueError('GitHub repository URL must be https://github.com/owner/repo')
        self.owner=parts[0];self.repo=parts[1].removesuffix('.git')
    def describe(self):
        return {'id':self.id,'name':self.name,'enabled':self.enabled,'url':self.url,'type':'github','repository':f'{self.owner}/{self.repo}'}
    @staticmethod
    def normalize_release(rel,provider_id,title,host_arch=None):
        if not isinstance(rel,dict) or rel.get('draft'):return {}
        tag=str(rel.get('tag_name') or rel.get('name') or 'latest')
        out={}
        for a in rel.get('assets') or []:
            name=str(a.get('name') or '')
            dl=a.get('browser_download_url')
            if not name.lower().endswith(INSTALLABLE) or not isinstance(dl,str) or not dl.startswith('https://'):continue
            if not _asset_supported(name,host_arch):continue
            low=name.lower()
            # MSI and obvious setup executables require an interactive installer flow;
            # don't advertise them as playable artifacts. Portable Windows EXEs remain supported.
            if low.endswith('.exe') and any(x in low for x in ('setup','installer','install-','install_')):continue
            runner='proton' if low.endswith('.exe') else 'native'
            sid=_slot(name,tag)
            digest=str(a.get('digest') or '')
            checksum=digest.split(':',1)[1] if digest.lower().startswith('sha256:') and len(digest.split(':',1)[1])==64 else None
            out[sid]={'provider':provider_id,'id':sid,'title':title,'version':tag,'asset':name,'kind':'http','url':dl,
                      'filename':name,'runner':runner,'executable':True,'description':rel.get('body') or '',
                      'size_bytes':int(a.get('size') or 0),'upload_date':rel.get('published_at') or rel.get('created_at'),
                      'checksum':checksum,'release_url':rel.get('html_url') or ''}
        return out
    async def refresh(self):
        # Conditional requests (a 304 costs no quota), a pause on a spent quota, github.com's pages meanwhile
        from ..core import github_releases as gh
        def fetch():
            try:return _releases(self.owner,self.repo,10)
            except (gh.Offline, PermissionError, ValueError) as exc:raise ValueError(gh.said(exc)) from None
        doc=await asyncio.to_thread(fetch)
        if not isinstance(doc,list):
            # An error payload is not "no release": keep what is known (search() serves it).
            raise ValueError(tr('GitHub ne répond pas comme prévu', 'GitHub did not answer as expected'))
        rels=[r for r in doc if isinstance(r,dict) and not r.get('draft')]
        # The newest stable release that has an installable asset, then the newest
        # pre-release with one. A newer "sources only" release used to hide the playable one.
        items={}
        for rel in [r for r in rels if not r.get('prerelease')]+[r for r in rels if r.get('prerelease')]:
            items=self.normalize_release(rel,self.id,self.name)
            if items:break
        if not items and self._items and self._empty_answers<2:
            # A transient empty answer (release being re-uploaded, API hiccup) must not
            # make known games vanish; three empty answers in a row are believed.
            self._empty_answers+=1;self._fetched=time.time();return
        self._empty_answers=0
        self._items=items;self._fetched=time.time()
    def _stale(self):return not self._items or time.time()-self._fetched>600
    async def search(self,q):
        if self._stale():
            try:await self.refresh()
            except Exception:
                if not self._items:return []
        q=(q or '').casefold().strip();out=[]
        for x in self._items.values():
            if not q or q in f"{x['title']} {x.get('version','')} {x.get('asset','')}".casefold():
                out.append({k:x.get(k) for k in ('provider','id','title','version','asset','runner','description','size_bytes','upload_date')})
        return out
    async def resolve(self,gid):
        if self._stale():
            try:await self.refresh()
            except Exception:
                if not self._items:raise
        x=self._items.get(gid);return dict(x) if x else None
