"""Canonical remote transport classification.

The URI is authoritative.  Untrusted provider metadata must never be able to route
an arbitrary HTTPS download through qBittorrent merely by declaring ``kind=torrent``.
"""
from __future__ import annotations

import base64
import hashlib
import re
import urllib.parse


NON_INSTALLABLE_HTTP_KINDS = {
    'hoster', 'ddl', 'landing', 'page', 'website', 'metadata', 'external',
}


def _value(uri) -> str:
    return str(uri or '').strip()


def is_magnet_uri(uri) -> bool:
    return _value(uri).lower().startswith('magnet:')


def is_https_torrent_url(uri) -> bool:
    value = _value(uri)
    try:
        parsed = urllib.parse.urlsplit(value)
    except Exception:
        return False
    if parsed.scheme.lower() != 'https' or not parsed.netloc:
        return False
    path = urllib.parse.unquote(parsed.path or '').casefold()
    return path.endswith('.torrent')


def is_http_torrent_url(uri) -> bool:
    value = _value(uri)
    try:
        parsed = urllib.parse.urlsplit(value)
    except Exception:
        return False
    if parsed.scheme.lower() != 'http' or not parsed.netloc:
        return False
    path = urllib.parse.unquote(parsed.path or '').casefold()
    return path.endswith('.torrent')



def torrent_btih(uri):
    """Canonical BTIH hex for a magnet, persisted source id, or qBittorrent hash."""
    value=_value(uri);raw=''
    if re.fullmatch(r'[0-9A-Fa-f]{40}',value):return value.casefold()
    if re.fullmatch(r'[A-Za-z2-7]{32}',value):raw=value
    elif is_magnet_uri(value):
        try:
            query=urllib.parse.parse_qs(urllib.parse.urlsplit(value).query)
            raw=next((str(x).split(':',2)[-1] for x in (query.get('xt') or []) if str(x).casefold().startswith('urn:btih:')), '')
        except Exception:raw=''
    else:
        m=re.search(r'btih:([0-9A-Fa-f]{40}|[A-Za-z2-7]{32})(?:$|[^0-9A-Za-z])',value,re.I);raw=m.group(1) if m else ''
    if re.fullmatch(r'[0-9A-Fa-f]{40}',raw):return raw.casefold()
    if re.fullmatch(r'[A-Za-z2-7]{32}',raw):
        try:return base64.b32decode(raw.upper()).hex()
        except Exception:return raw.casefold()
    return ''


def torrent_persistent_identity(uri):
    """Return a restart-safe torrent identity without persisting secrets.

    Magnet tracker parameters can contain private passkeys and signed .torrent URLs
    commonly carry temporary credentials. qBittorrent owns the transfer after enqueue,
    so GameDeck only needs a stable deduplication key on disk.
    """
    value=_value(uri)
    if is_magnet_uri(value):
        try:
            query=urllib.parse.parse_qs(urllib.parse.urlsplit(value).query)
            for xt in query.get('xt') or []:
                low=str(xt).strip().lower()
                if low.startswith('urn:btih:'):
                    h=low.split(':',2)[-1]
                    if re.fullmatch(r'[0-9a-f]{40}|[a-z2-7]{32}',h):return 'magnet:'+low
                if low.startswith('urn:btmh:') and re.fullmatch(r'1220[0-9a-f]{64}',low.split(':',2)[-1]):
                    return 'magnet:'+low
        except Exception:
            pass
        return 'magnet:sha256:'+hashlib.sha256(value.encode('utf-8','ignore')).hexdigest()
    if is_https_torrent_url(value):
        return 'torrent-url:sha256:'+hashlib.sha256(value.encode('utf-8','ignore')).hexdigest()
    if value.startswith(('torrent-file:sha256:','torrent-url:sha256:','magnet:urn:','magnet:sha256:')):
        return value
    return value

def canonical_remote_transport(uri):
    """Return ``(kind, transport)`` for supported remote URIs.

    Only a magnet URI or an HTTPS URL whose *path* ends in ``.torrent`` is a
    qBittorrent transport.  Every other HTTPS URI is direct HTTP regardless of
    the provider-declared kind.
    """
    value = _value(uri)
    if is_magnet_uri(value):
        return 'torrent', 'magnet'
    if is_https_torrent_url(value):
        return 'torrent', 'torrent-url'
    try:
        parsed = urllib.parse.urlsplit(value)
    except Exception:
        return '', ''
    if parsed.scheme.lower() == 'https' and parsed.netloc:
        return 'http', 'http'
    return '', ''


# Kinds that GameDeck installs through their own backend (butler, gogdl, flatpak,
# local path). An https URL they may carry is a store/product page, never the payload,
# so it must not turn them into a direct HTTP download.
NATIVE_INSTALLER_KINDS = frozenset({'itch', 'gogdl', 'flatpak', 'local', 'generated-demo'})


def canonicalize_remote_item(item):
    """Copy an install item and make its remote URI authoritative when present."""
    out = dict(item or {})
    uri = str(out.get('uri') or out.get('url') or '').strip()
    declared_kind = str(out.get('kind') or '').strip().lower()
    kind, transport = canonical_remote_transport(uri)
    if kind == 'http' and declared_kind in NATIVE_INSTALLER_KINDS:
        return out
    if kind:
        # URI authority prevents direct files from entering qBittorrent, but an
        # explicit hoster/landing-page marker is still meaningful: the HTTPS URL is
        # an HTML hand-off, not a downloadable game archive.
        if kind == 'http' and declared_kind in NON_INSTALLABLE_HTTP_KINDS:
            out['kind'] = 'metadata'
            out['transport'] = 'metadata'
            out['url'] = uri
            if out.get('uri') == uri:
                out.pop('uri', None)
            return out
        out['kind'] = kind
        out['transport'] = transport
        if kind == 'torrent':
            out['uri'] = uri
            # Avoid carrying a stale direct URL that can confuse later code.
            if out.get('url') == uri:
                out.pop('url', None)
        else:
            out['url'] = uri
            # Avoid a stale torrent URI alias after a malicious/malformed kind.
            if out.get('uri') == uri:
                out.pop('uri', None)
    return out


__all__ = [
    'is_magnet_uri', 'is_https_torrent_url', 'is_http_torrent_url', 'torrent_btih', 'torrent_persistent_identity',
    'canonical_remote_transport', 'canonicalize_remote_item', 'NON_INSTALLABLE_HTTP_KINDS',
]
