"""Small local resolvers for public file-hoster landing pages.

These resolvers intentionally support only deterministic HTTPS flows that can be
validated without a browser, captcha, account or third-party unlock service.  A
resolver may fetch only its own public landing/API origin and every returned URL is
checked against a narrow host/path allow-list before GameDeck trusts it.
"""
from __future__ import annotations

import functools
import html
import re
import urllib.error
import urllib.parse

from .secure_fetch import fetch_bytes, fetch_json_request
from .safety import safe_filename
from .direct_hoster_more import wanting  # noqa: F401 — which file of a page that lists several; used by the router
from .i18n import tr

_UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 GameDeck/2.2'
_MEDIAFIRE_DIRECT = re.compile(r'https://download\d+\.mediafire\.com/[^\s\"\'<>]+', re.I)
_MEDIAFIRE_DKEY = re.compile(r'https://(?:www\.)?mediafire\.com/(?:file|view|download)/[^\s\"\'<>?]+\?dkey=[^\s\"\'<>]+', re.I)
_ROOTZ_TOKEN = re.compile(r'\\?\"pageToken\\?\"\s*:\s*\\?\"([^\"\\]+)', re.I)
_CONTROL = re.compile(r'[\x00-\x20\x7f]')


def _parsed_https(url):
    raw=str(url or '').strip()
    if not raw or len(raw)>8192 or _CONTROL.search(raw):return None
    try:p=urllib.parse.urlsplit(raw)
    except ValueError:return None
    if p.scheme.casefold()!='https' or not p.hostname or p.username is not None or p.password is not None:return None
    return p


def _safe_name(value,fallback='download.bin'):
    raw=urllib.parse.unquote(str(value or '')).strip()
    try:return safe_filename(raw or fallback)
    except Exception:return safe_filename(fallback)


def _filename_from_url(url,fallback='download.bin'):
    p=_parsed_https(url)
    return _safe_name((p.path.rsplit('/',1)[-1] if p else '') or fallback,fallback)


def _pixel_id(url):
    p=_parsed_https(url)
    if not p or (p.hostname or '').casefold().removeprefix('www.')!='pixeldrain.com':return ''
    parts=[x for x in (p.path or '').split('/') if x]
    if len(parts)>=2 and parts[0].casefold()=='u' and re.fullmatch(r'[A-Za-z0-9_-]{2,128}',parts[1]):return parts[1]
    return ''


def _mediafire_page(url):
    p=_parsed_https(url);host=(p.hostname or '').casefold().removeprefix('www.') if p else ''
    return bool(p and (host=='mediafire.com' or host.endswith('.mediafire.com')) and not re.fullmatch(r'download\d+\.mediafire\.com',host))


def _rootz_id(url):
    p=_parsed_https(url);host=(p.hostname or '').casefold().removeprefix('www.') if p else ''
    if not p or host!='rootz.so':return ''
    m=re.fullmatch(r'/d/([A-Za-z0-9_-]{2,160})/?',p.path or '')
    return m.group(1) if m else ''


def known_hoster_name(url):
    return _known_hoster_name(url if isinstance(url,str) else str(url or ''))


@functools.lru_cache(maxsize=4096)
def _known_hoster_name(url):
    # Classify with one URL split. An earlier version memoized the result but still parsed
    # every cache miss up to four times, which is the common case on large catalogues.
    p=_parsed_https(url)
    if not p:return ''
    host=(p.hostname or '').casefold().removeprefix('www.');path=p.path or ''
    if host=='pixeldrain.com':
        parts=[x for x in path.split('/') if x]
        return 'PixelDrain' if len(parts)>=2 and parts[0].casefold()=='u' and re.fullmatch(r'[A-Za-z0-9_-]{2,128}',parts[1]) else ''
    if (host=='mediafire.com' or host.endswith('.mediafire.com')) and not re.fullmatch(r'download\d+\.mediafire\.com',host):return 'MediaFire'
    if host in ('fuckingfast.co','fuckingfast.net') and path.strip('/') and not path.startswith('/dl/'):return 'FuckingFast'
    if host=='rootz.so' and re.fullmatch(r'/d/[A-Za-z0-9_-]{2,160}/?',path):return 'Rootz'
    from .direct_hoster_more import more_name
    if more:=more_name(host,url):return more
    if host=='filekeeper.net' and path.strip('/'):return 'FileKeeper'
    return ''


def can_resolve_extra_hoster(url):
    return bool(known_hoster_name(url))


def pixeldrain_name(url):
    """The file's real name for a PixelDrain page or API link, '' when unknown. GameSourceHub gave
    the three volumes of Sons of the Forest under their PixelDrain ids (« 7rxCtShy »): 7-Zip found no « part2 »."""
    p=_parsed_https(url);parts=[x for x in ((p.path if p else '') or '').split('/') if x]
    if not p or (p.hostname or '').casefold().removeprefix('www.')!='pixeldrain.com':return ''
    file_id=parts[1] if len(parts)>=2 and parts[0].casefold()=='u' else parts[2] if len(parts)>=3 and parts[:2]==['api','file'] else ''
    if not re.fullmatch(r'[A-Za-z0-9_-]{2,128}',file_id):return ''
    try:doc,_=fetch_json_request('https://pixeldrain.com/api/file/'+file_id+'/info',headers={'User-Agent':_UA,'Accept':'application/json'},timeout=12,max_bytes=256*1024)
    except Exception:return ''
    return _safe_name(doc.get('name'),'') if isinstance(doc,dict) and doc.get('name') else ''


def _resolve_pixeldrain(url):
    file_id=_pixel_id(url)
    if not file_id:return None
    endpoint='https://pixeldrain.com/api/file/'+urllib.parse.quote(file_id,safe='')+'/info'
    try:doc,_=fetch_json_request(endpoint,headers={'User-Agent':_UA,'Accept':'application/json'},timeout=12,max_bytes=256*1024)
    except urllib.error.HTTPError as exc:
        if exc.code==404:raise RuntimeError(tr('PixelDrain : fichier introuvable ou supprimé', 'PixelDrain: file not found or deleted')) from exc
        raise RuntimeError(tr(f'PixelDrain : vérification impossible (HTTP {exc.code})', f'PixelDrain: check impossible (HTTP {exc.code})')) from exc
    except Exception as exc:raise RuntimeError(tr(f'PixelDrain : vérification impossible ({exc})', f'PixelDrain: check impossible ({exc})')) from exc
    if not isinstance(doc,dict):raise RuntimeError(tr('PixelDrain : réponse API invalide', 'PixelDrain: invalid API answer'))
    if doc.get('can_download') is False or doc.get('availability'):
        raise RuntimeError(tr('PixelDrain : fichier temporairement indisponible au téléchargement', 'PixelDrain: file temporarily unavailable for download'))
    direct='https://pixeldrain.com/api/file/'+urllib.parse.quote(file_id,safe='')+'?download'
    return [{'url':direct,'filename':_safe_name(doc.get('name') or file_id+'.bin')}]


def _decode_page(raw):
    return raw.decode('utf-8','ignore') if isinstance(raw,(bytes,bytearray)) else str(raw or '')


def _resolve_mediafire(url):
    if not _mediafire_page(url):return None
    try:raw,_=fetch_bytes(url,headers={'User-Agent':_UA,'Accept':'text/html,application/xhtml+xml'},timeout=20,max_bytes=3*1024*1024)
    except Exception as exc:raise RuntimeError(tr(f'MediaFire : page inaccessible ({exc})', f'MediaFire: page unreachable ({exc})')) from exc
    text=html.unescape(_decode_page(raw)).replace('\\/','/')
    match=_MEDIAFIRE_DIRECT.search(text) or _MEDIAFIRE_DKEY.search(text)
    if not match:raise RuntimeError(tr('MediaFire : aucun lien de fichier exploitable trouvé (page modifiée, délai ou protection)', 'MediaFire: no usable file link found (page changed, delay or protection)'))
    direct=match.group(0)
    p=_parsed_https(direct);host=(p.hostname or '').casefold().removeprefix('www.') if p else ''
    allowed=bool(p and (re.fullmatch(r'download\d+\.mediafire\.com',host) or host=='mediafire.com'))
    if not allowed:raise RuntimeError(tr('MediaFire : cible de téléchargement hors domaine refusée', 'MediaFire: download target outside the domain refused'))
    return [{'url':direct,'filename':_filename_from_url(direct)}]


def _resolve_fuckingfast(url):
    # Hydra 4.3 flow (htmx /f/<id>/go → HX-Redirect, .co and .net), legacy
    # window.open pages included; see direct_hoster_flows.
    from .direct_hoster_flows import resolve_fuckingfast
    return resolve_fuckingfast(url)


def _resolve_filekeeper(url):
    from .direct_hoster_flows import resolve_filekeeper
    return resolve_filekeeper(url)


def _resolve_rootz(url):
    file_id=_rootz_id(url)
    if not file_id:return None
    page='https://www.rootz.so/d/'+urllib.parse.quote(file_id,safe='')
    try:raw,_=fetch_bytes(page,headers={'User-Agent':_UA,'Accept':'text/html'},timeout=20,max_bytes=3*1024*1024)
    except Exception as exc:raise RuntimeError(tr(f'Rootz : page inaccessible ({exc})', f'Rootz: page unreachable ({exc})')) from exc
    match=_ROOTZ_TOKEN.search(_decode_page(raw))
    if not match:raise RuntimeError(tr('Rootz : jeton de page introuvable', 'Rootz: page key not found'))
    token=match.group(1)
    if len(token)>4096 or any(ch in token for ch in '\r\n'):raise RuntimeError(tr('Rootz : jeton de page invalide', 'Rootz: invalid page key'))
    api='https://www.rootz.so/api/files/download-by-short?shortId='+urllib.parse.quote(file_id,safe='')
    headers={'User-Agent':_UA,'Accept':'application/json','Referer':page,'X-Page-Token':token}
    try:doc,_=fetch_json_request(api,headers=headers,timeout=15,max_bytes=512*1024)
    except urllib.error.HTTPError as exc:
        if exc.code==404:raise RuntimeError(tr('Rootz : fichier introuvable ou supprimé', 'Rootz: file not found or deleted')) from exc
        raise RuntimeError(tr(f'Rootz : API indisponible (HTTP {exc.code})', f'Rootz: API unavailable (HTTP {exc.code})')) from exc
    except Exception as exc:raise RuntimeError(tr(f'Rootz : API indisponible ({exc})', f'Rootz: API unavailable ({exc})')) from exc
    data=(doc or {}).get('data') if isinstance(doc,dict) else None
    if not isinstance(doc,dict) or not doc.get('success') or not isinstance(data,dict) or not data.get('fileId'):
        raise RuntimeError(tr('Rootz : aucun fichier téléchargeable retourné par l’API', 'Rootz: no downloadable file returned by the API'))
    if data.get('status') not in (None,'','active'):raise RuntimeError(tr('Rootz : fichier supprimé', 'Rootz: file deleted') if str(data.get('status')).casefold() in ('deleted','removed') else tr(f"Rootz : fichier indisponible (état « {str(data.get('status'))[:64]} »)", f"Rootz: file unavailable (state “{str(data.get('status'))[:64]}”)"))
    if data.get('downloadAllowed') is False:raise RuntimeError(tr('Rootz : téléchargement refusé pour ce fichier', 'Rootz: download refused for this file'))
    if data.get('passwordProtected') is True:raise RuntimeError(tr('Rootz : fichier protégé par mot de passe', 'Rootz: password-protected file'))
    fid=str(data.get('fileId') or '')
    if not re.fullmatch(r'[A-Za-z0-9_-]{2,200}',fid):raise RuntimeError(tr('Rootz : identifiant de fichier invalide', 'Rootz: invalid file identifier'))
    direct='https://www.rootz.so/api/files/proxy-download/'+urllib.parse.quote(fid,safe='')
    return [{'url':direct,'filename':_safe_name(data.get('fileName') or file_id+'.bin')}]


def resolve_extra_hoster(url,origin=''):
    """Return ``(hoster_name, parts)`` or ``None`` for an unsupported URL. `origin`: the source of the release, for a
    hoster that serves a file only to visitors of the site it is published on."""
    name=known_hoster_name(url)
    if not name:return None
    fn={'PixelDrain':_resolve_pixeldrain,'MediaFire':_resolve_mediafire,'FuckingFast':_resolve_fuckingfast,'Rootz':_resolve_rootz,'FileKeeper':_resolve_filekeeper}.get(name)
    from .direct_hoster_more import resolve_more
    try:parts=fn(url) if fn else resolve_more(name,url,origin)
    finally:
        from .console_browser import close_views
        close_views()  # A hidden browser view opened for a waiting page never outlives its flow.
    if not parts:raise RuntimeError(tr(f'{name} : aucun fichier direct utilisable', f'{name}: no usable direct file'))
    return name,parts


__all__=['can_resolve_extra_hoster','known_hoster_name','resolve_extra_hoster']
