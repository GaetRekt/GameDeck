"""Transport URI, magnet and artwork normalization for release metadata."""
import hashlib
import re
import urllib.parse
from .release_metadata_shared import ARCHIVE_EXTENSIONS, _norm_spaces

def first_uri(item):
    """Return the first usable transport URI from common Hydra-like schemas."""
    d = item.get("download") if isinstance(item.get("download"), dict) else {}
    direct = [
        d.get("uri"), d.get("url"), d.get("magnet"), d.get("torrent"),
        item.get("magnet"), item.get("magnetUri"), item.get("uri"),
        item.get("url"), item.get("downloadUrl"), item.get("torrentUrl"),
    ]
    for value in direct:
        if isinstance(value, str) and value.strip():
            return value.strip()
    uris = item.get("uris")
    if isinstance(uris, list):
        # Prefer an installable transport over metadata-only strings.
        strings = [str(x).strip() for x in uris if isinstance(x, str) and str(x).strip()]
        for prefix in ("magnet:", "https://", "http://"):
            hit = next((x for x in strings if x.lower().startswith(prefix)), None)
            if hit:
                return hit
    return ""

def magnet_fields(uri):
    if not isinstance(uri, str) or not uri.lower().startswith("magnet:"):
        return {"dn": "", "size_bytes": 0}
    try:
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(uri).query)
    except Exception:
        return {"dn": "", "size_bytes": 0}
    name = urllib.parse.unquote_plus((q.get("dn") or [""])[0]).strip()
    try:
        size = int((q.get("xl") or ["0"])[0])
    except (TypeError, ValueError):
        size = 0
    return {"dn": name, "size_bytes": max(0, size)}

def _stem_download_name(name):
    value = urllib.parse.unquote_plus(str(name or "")).strip()
    lower = value.lower()
    for ext in ARCHIVE_EXTENSIONS:
        if lower.endswith(ext):
            value = value[:-len(ext)]
            break
    # Remove common multipart/archive fragments without touching names such as BeamNG.drive.
    value = re.sub(r"\.part\d+$", "", value, flags=re.I)
    value = value.replace("_", " ")
    return _norm_spaces(value)

def transport_fingerprint(uri):
    """Stable payload identity for exact duplicate transports.

    Magnet tracker/query variations are reduced to the BTIH when present. HTTPS
    artifacts use a normalized URL hash. This is *not* the game identity; it is
    only used to collapse duplicate source rows for the exact same payload.
    """
    value=str(uri or '').strip()
    if not value:return ''
    if value.lower().startswith('magnet:'):
        try:q=urllib.parse.parse_qs(urllib.parse.urlsplit(value).query)
        except Exception:q={}
        for xt in q.get('xt') or []:
            xt=str(xt or '')
            if xt.lower().startswith('urn:btih:'):
                return 'btih:'+xt.split(':',2)[-1].casefold()
        return 'magnet:sha256:'+hashlib.sha256(value.encode('utf-8','ignore')).hexdigest()
    if value.lower().startswith(('https://','http://')):
        try:
            u=urllib.parse.urlsplit(value)
            norm=urllib.parse.urlunsplit((u.scheme.casefold(),u.netloc.casefold(),u.path,u.query,''))
        except Exception:norm=value
        return 'url:'+hashlib.sha1(norm.encode('utf-8','ignore')).hexdigest()
    return ''

def extract_artwork(item):
    """Normalize common optional artwork field names."""
    out = {}
    art = item.get("artwork")
    if isinstance(art, dict):
        for k in ("cover", "hero", "logo", "header", "icon"):
            if isinstance(art.get(k), str) and art.get(k).startswith("https://"):
                out[k] = art[k]
    aliases = {
        "cover": ("cover", "coverUrl", "cover_url", "poster", "posterUrl", "image", "imageUrl", "image_url"),
        "hero": ("hero", "heroUrl", "background", "backgroundUrl"),
        "header": ("header", "headerUrl", "banner", "bannerUrl"),
        "logo": ("logo", "logoUrl"),
        "icon": ("icon", "iconUrl"),
    }
    for dest, names in aliases.items():
        if out.get(dest):
            continue
        for name in names:
            v = item.get(name)
            if isinstance(v, str) and v.startswith("https://"):
                out[dest] = v
                break
    return out
