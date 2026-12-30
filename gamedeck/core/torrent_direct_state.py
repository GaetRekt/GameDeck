"""Persistent-state hygiene for direct HTTPS payload descriptors."""
from __future__ import annotations

import re
import urllib.parse



def validate_direct_url(value):
    """Return normalized HTTPS URL or empty string for invalid/unbounded descriptors."""
    raw=str(value or '').strip()
    if not raw or len(raw)>8192 or any(ord(c)<32 or ord(c)==127 for c in raw):return ''
    try:
        parsed=urllib.parse.urlsplit(raw);port=parsed.port
    except (TypeError,ValueError):return ''
    if parsed.scheme.casefold()!='https' or not parsed.hostname or parsed.username is not None or parsed.password is not None:return ''
    if port is not None and not 1<=port<=65535:return ''
    return raw


_PIXELDRAIN=re.compile(r'^https://(?:www\.)?pixeldrain\.com/api/file/([A-Za-z0-9_-]{2,128})(?:\?download)?$')


def stable_hoster_url(url):
    """A PixelDrain file's API address is public, carries no token and accepts
    ``Range`` — 63 Days and Bloons TD 6 went to « lien temporaire non persisté » after a restart of Decky though. Its
    canonical form is kept across restarts; any other hoster's resolved link still is not."""
    m=_PIXELDRAIN.match(str(url or '').strip())
    return f'https://pixeldrain.com/api/file/{m.group(1)}?download' if m else ''


def _resumable_url(url):
    """Keep only URLs that contain no credential-like transient component."""
    stable=stable_hoster_url(url)
    if stable:return stable
    raw=str(url or '').strip()
    try:p=urllib.parse.urlsplit(raw)
    except (TypeError,ValueError):return ''
    if p.scheme.casefold()!='https' or not p.hostname:return ''
    if p.username is not None or p.password is not None or p.query or p.fragment:return ''
    return raw


def direct_candidate_urls(part):
    out=[]
    for value in [part.get('url'), *(part.get('mirrors') or [])]:
        value=str(value or '').strip()
        if value and value not in out:out.append(value)
    return out


def runtime_direct_headers(item, raw):
    """Trust request headers only when attached by a GameDeck-controlled runtime resolver."""
    if not item.get('_trusted_hoster_resolution') or not isinstance(raw.get('_headers'),dict):return {}
    allowed={'cookie','user-agent','referer','authorization'}
    return {str(k):str(v) for k,v in raw['_headers'].items() if str(k).casefold() in allowed and v}


def hoster_page(part):
    """The public hoster page a part's link came from, when GameDeck has its own flow for that page. Not a secret:
    it is the address the source publishes. Kept so that a restarted transfer can ask the hoster for a new link."""
    from .direct_hoster import can_resolve_known_hoster
    page=validate_direct_url(part.get('_hoster_page') or part.get('hoster_page'))
    return page if page and can_resolve_known_hoster(page) else ''


def persistent_direct_parts(parts):
    """Return restart-safe descriptors plus whether any volume needs re-resolution."""
    out=[];requires_source=False
    for raw in parts or []:
        if not isinstance(raw,dict):continue
        secret_headers=bool(raw.get('_headers') or raw.get('_expires_at') or raw.get('_gsh_refresh') or raw.get('_ephemeral_resolution'))
        everyone=[raw.get('url'),*(raw.get('mirrors') or [])]
        # A header-less PixelDrain address stays even when the part came from a hoster resolution
        candidates=[u for u in everyone if stable_hoster_url(u)] if secret_headers and not raw.get('_headers') else ([] if secret_headers else everyone)
        page=hoster_page(raw)
        if secret_headers and not page and not candidates:requires_source=True
        safe=[]
        for candidate in candidates:
            candidate=_resumable_url(candidate)
            if candidate and candidate not in safe:safe.append(candidate)
        if not safe and not page:requires_source=True
        out.append({
            'url':safe[0] if safe else '',
            'mirrors':safe[1:],
            'filename':str(raw.get('filename') or ''),
            'checksum':raw.get('checksum'),
            **({'hoster_page':page} if page else {}),
        })
    return out,requires_source


def private_context(item, raw, row, index, count):
    if item.get('_trusted_hoster_resolution'):
        row={**row,'_ephemeral_resolution':True}
        if hoster_page(raw):
            row['_hoster_page']=hoster_page(raw)
            if raw.get('_hoster_deferred'):row.update(url='',mirrors=[])  # No link yet: the page is not the file.
            resume=(item.get('_hoster_resume') or {}).get(hoster_page(raw)) if isinstance(item.get('_hoster_resume'),dict) else None
            if callable(resume):row['_hoster_resume']=resume  # The visit « Installer » began, continued by the transfer; never written to disk.
    if item.get('_trusted_hoster_resolution') and raw.get('_expires_at'):
        return {**row,'_expires_at':raw['_expires_at'],'_gsh_refresh':item.get('_gsh_refresh'),'_part_index':index,'_part_count':count}
    return row
