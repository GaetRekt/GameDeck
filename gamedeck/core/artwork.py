import asyncio
import base64
import hashlib
import os
import re
import stat
import time
from pathlib import Path

from .secure_fetch import download_https
from .safety import safe_id
from .i18n import tr

MAX_ART_BYTES = 12 * 1024 * 1024
USED_NOTED_S = 7 * 86400
KINDS = {'cover', 'hero', 'logo', 'header', 'icon'}
# Steam serves the same library asset paths from several CDN hosts and rotates them.
STEAM_CDN_HOSTS = ('steamcdn-a.akamaihd.net', 'cdn.cloudflare.steamstatic.com', 'cdn.akamai.steamstatic.com')


def url_candidates(url):
    """The given URL first, then safe Steam asset/host fallbacks.

    Steam's old catalogue is inconsistent about exposing the 2x portrait asset:
    many titles have ``library_600x900.jpg`` but no ``library_600x900_2x.jpg``.
    GameDeck used only the 2x form, so a correctly matched old game could still
    render as Steam's blue text-only tile.  Try the sibling resolution before the
    sibling CDN hosts; no fuzzy/third-party URL is introduced here.
    """
    out = [url]
    path_variants=[url]
    if '/library_600x900_2x.jpg' in url:
        path_variants.append(url.replace('/library_600x900_2x.jpg','/library_600x900.jpg'))
    elif '/library_600x900.jpg' in url:
        path_variants.append(url.replace('/library_600x900.jpg','/library_600x900_2x.jpg'))
    for variant in path_variants:
        if variant not in out:out.append(variant)
        for host in STEAM_CDN_HOSTS:
            if f'//{host}/' in variant:
                for other in STEAM_CDN_HOSTS:
                    alt = variant.replace(f'//{host}/', f'//{other}/')
                    if alt not in out:
                        out.append(alt)
                break
    return out

class ArtworkManager:
    def __init__(self, root):
        self.root = Path(root)
        if self.root.is_symlink():
            raise RuntimeError(tr('Dossier des images non sûr : lien symbolique refusé', 'Unsafe images folder: symbolic link refused'))
        self.root.mkdir(parents=True, exist_ok=True)
        if self.root.is_symlink() or not self.root.is_dir():
            raise RuntimeError(tr('Dossier des images invalide', 'Invalid images folder'))
        # URLs whose every candidate just failed (404, HTML error page, timeout).
        # Retried after FAIL_TTL instead of on every Steam repair pass.
        self._failed = {}

    FAIL_TTL = 1800.0
    FAIL_MAX = 4096

    def recently_failed(self, url):
        at = self._failed.get(url)
        if at is None:
            return False
        if time.monotonic() - at < self.FAIL_TTL:
            return True
        self._failed.pop(url, None)
        return False

    def _note_failure(self, url):
        if len(self._failed) >= self.FAIL_MAX:
            for old in list(self._failed)[: self.FAIL_MAX // 4]:
                self._failed.pop(old, None)
        self._failed[url] = time.monotonic()


    @classmethod
    def _image_type(cls, path):
        try:
            with open(path, 'rb') as fh:
                head = fh.read(16)
        except OSError:
            return None
        if head.startswith(b'\x89PNG\r\n\x1a\n'):return 'png'
        if head.startswith(b'\xff\xd8\xff'):return 'jpg'
        if head.startswith(b'RIFF') and len(head)>=12 and head[8:12]==b'WEBP':return 'webp'
        return None


    @classmethod
    def _download(cls, url, target, allow_webp=False, timeout=20):
        tmp = target.with_name(f'{target.name}.{os.urandom(4).hex()}.part')   # its own: two reads of one picture never share a file
        try:
            download_https(url, tmp, headers={'User-Agent':'GameDeck/2.2'}, timeout=timeout, max_bytes=MAX_ART_BYTES)
            # A CDN can answer 200 with an HTML error page: never store that as artwork.
            typ=cls._image_type(tmp)
            if not typ or (typ=='webp' and not allow_webp):
                raise ValueError(tr('Réponse non-image/format non autorisé ignorée', 'Non-image or unsupported-format response ignored'))
            tmp.replace(target)
        finally:
            try: tmp.unlink(missing_ok=True)
            except OSError: pass

    def _cached_target(self, target):
        try:
            st=target.stat()
            good=target.is_file() and 0<st.st_size<=MAX_ART_BYTES and bool(self._image_type(target))
            if good and time.time()-st.st_mtime>USED_NOTED_S:os.utime(target)   # Still used: the last to go (artwork_room)
            return good
        except OSError:return False

    def _cleanup_kind(self, gid, kind, target):
        own=re.compile(re.escape(f'{gid}-{kind}')+r'(-[0-9a-f]{10})?\.[a-z]+$')
        for old in self.root.glob(f'{gid}-{kind}*'):
            if old!=target and own.fullmatch(old.name):
                try:old.unlink()
                except OSError:pass

    async def fetch(self, game_id, artwork, force=False, allow_webp=False, budget=None, revisions=None):
        """Download/cache artwork URLs; ``budget`` bounds the whole call in seconds.

        Each URL has up to six CDN/resolution candidates at 20 s each. Callers that
        wrap this in ``asyncio.wait_for`` (the Steam artwork RPC) used to be cancelled while
        a worker thread kept downloading the abandoned candidate. With a budget every
        candidate gets only the remaining time and the call returns cleanly before the
        caller's own deadline."""
        out={};gid=safe_id(game_id)
        stop_at=(time.monotonic()+max(1.0,float(budget))) if budget else None
        for kind,url in (artwork or {}).items():
            if kind not in KINDS or not isinstance(url,str) or not url.startswith('https://'): continue
            suffix=Path(url.split('?')[0]).suffix.lower()
            if suffix not in {'.png','.jpg','.jpeg','.webp'}:suffix='.img'
            tag=hashlib.sha1(url.encode()).hexdigest()[:10]
            target=self.root/f'{gid}-{kind}-{tag}{suffix}'
            if not force and await asyncio.to_thread(self._cached_target,target):
                digest=(revisions or {}).get(kind)
                if not digest or await asyncio.to_thread(self._matches_revision,target,digest):out[kind]=str(target);continue
            if not force and self.recently_failed(url):continue
            for candidate in url_candidates(url):
                remaining=None if stop_at is None else stop_at-time.monotonic()
                if remaining is not None and remaining<1.0:break
                try:
                    await asyncio.to_thread(self._download,candidate,target,allow_webp,timeout=20 if remaining is None else max(1.0,min(20.0,remaining)));out[kind]=str(target);break
                except Exception:continue
            if kind not in out:
                # A budget cut is not a verdict on the URL: only full failures are remembered.
                if stop_at is None or stop_at-time.monotonic()>=1.0:self._note_failure(url)
                continue
            self._failed.pop(url,None)
            await asyncio.to_thread(self._cleanup_kind,gid,kind,target)
        return out

    @staticmethod
    def _matches_revision(path, expected):
        if not re.fullmatch('[0-9a-f]{64}',str(expected or '')):return True
        try:
            h=hashlib.sha256()
            fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
            with os.fdopen(fd,'rb') as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):return False
                remaining=MAX_ART_BYTES+1
                while remaining:
                    chunk=stream.read(min(remaining,256*1024))
                    if not chunk:break
                    h.update(chunk);remaining-=len(chunk)
                if remaining<=0:return False
            return h.hexdigest()==expected
        except OSError:return False

    def encode(self,path):
        p=Path(path or '')
        flags=os.O_RDONLY|getattr(os,'O_CLOEXEC',0)|getattr(os,'O_NOFOLLOW',0)
        try:
            fd=os.open(p,flags);st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_size<=0 or st.st_size>MAX_ART_BYTES:
                os.close(fd);return {'ok':False,'error':'Artwork file invalid or too large'}
            with os.fdopen(fd,'rb',closefd=True) as fh:data=fh.read(MAX_ART_BYTES+1)
        except OSError:return {'ok':False,'error':'Artwork file not found'}
        if len(data)>MAX_ART_BYTES:return {'ok':False,'error':'Artwork file too large'}
        typ=None
        if data.startswith(b'\x89PNG\r\n\x1a\n'):typ='png'
        elif data.startswith(b'\xff\xd8\xff'):typ='jpg'
        elif data.startswith(b'RIFF') and len(data)>=12 and data[8:12]==b'WEBP':typ='webp'
        if not typ:return {'ok':False,'error':tr('Image PNG, JPEG ou WebP requise', 'A PNG, JPEG or WebP image is required')}
        # SteamClient is most reliable with PNG/JPEG. WebP is intentionally returned
        # to the Decky frontend, where Chromium decodes it to PNG via canvas before
        # SetCustomArtworkForApp. This fixes provider artwork that looked correct in
        # GameDeck search cards but never appeared on the Steam library tile.
        return {'ok':True,'image_type':typ,'base64':base64.b64encode(data).decode('ascii')}
