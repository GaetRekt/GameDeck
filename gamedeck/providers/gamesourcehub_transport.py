"""Synchronous GameSourceHub URI normalization; row conversion runs off the event loop."""
import re
from .gsh_download_selection import display_metadata; from .gsh_link_access import public_access
import urllib.parse
from pathlib import Path
from .gamesourcehub_contract import GSH_URI_TEXT_KEYS, structured_method_variants
from ..core.download_checksum import verifiable_checksum

GSH_SCHEMA = 'gamesourcehub-manifest-v1'


def _text(value, limit=1000):
    value = str(value or '').strip()
    return value[:limit]


def _safe_dict(value):
    return dict(value) if isinstance(value, dict) else {}


def _safe_list(value):
    return list(value) if isinstance(value, list) else []


def _gsh_uris(item):
    """Return a sanitized list of GameSourceHub transport descriptors.

    GameSourceHub manifest-v1 uses ``uris`` objects instead of Hydra's plain URI
    strings. GameDeck never executes manifest-supplied commands; only magnet/HTTP(S)
    transport metadata is retained here.
    """
    out = []
    for raw in _safe_list(item.get('uris')):
        if isinstance(raw, str):
            url = raw.strip()
            row = {'url': url}
        elif isinstance(raw, dict):
            url = _text(raw.get('url'), 8192)
            row = {
                'url': url,
                'kind': _text(raw.get('kind'), 32),
                'label': _text(raw.get('label'), 256),
                'host': _text(raw.get('host'), 256),
                'filename': _text(raw.get('filename') or raw.get('name'), 255),
            }
            row.update(display_metadata(raw))
            for key in GSH_URI_TEXT_KEYS:  # + GameSourceHub transport contract fields
                if raw.get(key) not in (None,''):row[key]=_text(raw.get(key),256)
            for key in ('requires_existing_game','aria2c_ready'):
                if isinstance(raw.get(key),bool):row[key]=raw.get(key)
            if _text(raw.get('source_url'),8192).lower().startswith('https://'):row['source_url']=_text(raw.get('source_url'),8192)
            if (access:=public_access(raw,url)):row['link_access']=access  # The source's public container password: shown to the person, never logged.
            try:
                if raw.get('size_bytes') is not None:
                    row['size_bytes'] = max(0, int(raw.get('size_bytes') or 0))
            except (TypeError, ValueError):
                pass
            checksum = _text(raw.get('checksum') or raw.get('sha256') or raw.get('sha512'), 160)
            if checksum:
                if raw.get('sha256') and ':' not in checksum:
                    checksum = 'sha256:' + checksum
                elif raw.get('sha512') and ':' not in checksum:
                    checksum = 'sha512:' + checksum
                if verifiable_checksum(checksum):row['checksum'] = verifiable_checksum(checksum)  # btih/crc dropped
        else:
            continue
        if not url:
            continue
        lower = url.lower()
        # Match the existing Hydra provider's installable transport policy.
        if not (lower.startswith('magnet:') or lower.startswith('https://')):
            continue
        # URI decides torrent; explicit hoster/landing markers stay non-file transports.
        declared = str(row.get('kind') or '').lower()
        if lower.startswith('magnet:'):
            row['kind'] = 'magnet'
        elif lower.split('?', 1)[0].endswith('.torrent'):
            row['kind'] = 'torrent'
        elif declared in {'hoster', 'ddl', 'landing', 'page', 'website', 'metadata', 'external', 'resolver', 'resolver-only'}:
            row['kind'] = declared
        elif lower.startswith('https://archive.org/details/'):
            row['kind'] = 'landing'  # Metadata page, never payload
        else:
            row['kind'] = 'direct'
        out.append({k: v for k, v in row.items() if v not in (None, '')})
    return out


# Transport kinds GameDeck can install without a human: a hoster/landing page
# (1fichier, Mega, Google Drive, "page", "ddl"…) is an HTML page, not the file.
INSTALLABLE_HTTP_KINDS = {'direct', 'file', 'http', 'https', 'torrent'}

def _installable(row):
    url = str(row.get('url') or '')
    lower = url.lower()
    if lower.startswith('magnet:'):
        return True
    if not lower.startswith('https://'):
        return False
    if lower.split('?', 1)[0].endswith('.torrent'):
        return True
    return str(row.get('kind') or 'direct').lower() in INSTALLABLE_HTTP_KINDS


def _https_artwork(value):
    """Only https:// string URLs survive (manifest artwork is untrusted)."""
    from ..core.artwork_roles import project_artwork
    return project_artwork({'artwork':value})


def _bounded_extra(extra, limit=16 * 1024):
    """Keep ``extra`` only while it stays small: it is copied into catalog.json for every
    row, and a manifest can put anything there."""
    try:
        import json as _json
        if len(_json.dumps(extra, ensure_ascii=False, default=str)) <= limit:
            return extra
    except (TypeError, ValueError):
        pass
    return {k: v for k, v in extra.items() if isinstance(v, (str, int, float, bool)) and len(str(v)) <= 512}


def _primary_uri(rows):
    rows = [r for r in (rows or []) if _installable(r)]
    if not rows:
        return ''
    # Prefer transports GameDeck can hand to qBittorrent directly, then HTTPS files.
    for prefix in ('magnet:',):
        hit = next((x.get('url', '') for x in rows if str(x.get('url', '')).lower().startswith(prefix)), '')
        if hit:
            return hit
    hit = next((x.get('url', '') for x in rows if str(x.get('url', '')).lower().split('?', 1)[0].endswith('.torrent')), '')
    if hit:
        return hit
    return str(rows[0].get('url') or '')


def _kind_transport(uri):
    lower = str(uri or '').lower()
    if lower.startswith('magnet:'):
        return 'torrent', 'magnet'
    if lower.startswith('https://') and lower.split('?', 1)[0].endswith('.torrent'):
        return 'torrent', 'torrent-url'
    if lower.startswith('https://'):
        return 'http', 'http'
    return 'metadata', 'metadata'



def _host_service(value):
    """Human hoster name without leaking full URLs/query tokens."""
    raw=str(value or '').strip()
    try:
        host=(urllib.parse.urlsplit(raw).hostname or raw).casefold().removeprefix('www.')
    except Exception:
        host=raw.casefold().removeprefix('www.')
    aliases=(
        ('gofile.io','GoFile'),('mediafire.com','MediaFire'),('mega.nz','MEGA'),('mega.io','MEGA'),
        ('1fichier.com','1fichier'),('pixeldrain.com','PixelDrain'),('buzzheavier.com','Buzzheavier'),
        ('fuckingfast.co','FuckingFast'),('fuckingfast.net','FuckingFast'),('rootz.so','Rootz'),('datanodes.to','Datanodes'),('vikingfile.com','VikingFile'),('vik1ngfile.site','VikingFile'),('swiftuploads.com','SwiftUploads'),('up-4ever.net','Up-4ever'),('file-me.top','File-me'),('file-me.com','File-me'),('filekeeper.net','FileKeeper'),('zovo.to','Zovo'),
        ('qiwi.gg','Qiwi'),('drive.google.com','Google Drive'),('dropbox.com','Dropbox'),
        ('workupload.com','Workupload'),('krakenfiles.com','KrakenFiles'),('mixdrop','MixDrop'),
    )
    for token,label in aliases:
        if token in host:return label
    return host[:80] if host and '.' in host else raw[:80]

def _method_hosts(rows):
    out=[]
    for row in rows or []:
        label=_host_service(row.get('host') or row.get('url') or '')
        if label and label not in out: out.append(label)
    return out[:8]

GSH_METHOD_MARKER = '::method:'


def _split_gsh_method_id(gid):
    raw = str(gid or '')
    if GSH_METHOD_MARKER not in raw:
        return raw, ''
    base, method = raw.rsplit(GSH_METHOD_MARKER, 1)
    return base, method


# Historical import surface used by ManifestProvider/tests.
from .gamesourcehub_multipart import (
    _safe_filename_hint, _direct_filename, _multipart_descriptor, _multipart_http_parts,
)
