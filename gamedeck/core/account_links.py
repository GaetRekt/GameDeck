"""Links that only a signed-in visitor of the source's own site can download are never offered nor tried.

The archives an Online-Fix release keeps on its own upload server (``uploads.online-fix.me/uploads/…``) answer 403 to
anyone, and 401 once the request comes from that server's pages: they need the site's account, which GameDeck never has.
Listed as a mirror beside a host that works (pixeldrain), such a link turned a transfer into « 403 on every mirror » as soon
as the first host was busy, and a way whose only link it was could not give anything. The same server's ``.torrent`` files
need no account and stay.

``without_account_links`` takes these links out of a download way (its link, its mirrors, its parts and what the window
shows of them); a way left with no link is no longer a way.
"""
import urllib.parse

ACCOUNT_ONLY = (('uploads.online-fix.me', '/uploads/'),)
DIRECT_KINDS = ('http', 'direct')
RESOLVED_KINDS = ('resolver',)


def needs_account(url):
    """True for a link only a signed-in visitor of the source's site can download."""
    try:
        parts = urllib.parse.urlsplit(str(url or '').strip())
    except ValueError:
        return False
    host = (parts.hostname or '').casefold()
    return any(host == name and parts.path.startswith(prefix) for name, prefix in ACCOUNT_ONLY)


def _host(url):
    try:
        return (urllib.parse.urlsplit(str(url or '')).hostname or '').casefold()
    except ValueError:
        return ''


def _part(part):
    """A volume with its usable links only, or None when none is left."""
    links = [u for u in [part.get('url'), *(part.get('mirrors') or [])] if isinstance(u, str) and u.strip() and not needs_account(u)]
    if not links:
        return None
    return {**part, 'url': links[0], 'mirrors': links[1:]}


def without_account_links(row):
    """``row`` (a download way or a resolved item) without its account-only links; ``row`` itself when it has none,
    None when nothing downloadable is left."""
    if not isinstance(row, dict):
        return row
    listed = [u for u in [row.get('url'), *(row.get('mirrors') or [])] if isinstance(u, str) and u.strip()]
    parts = row.get('parts') if isinstance(row.get('parts'), list) else []
    shown = row.get('download_uris') if isinstance(row.get('download_uris'), list) else []
    every = listed + [u for p in parts if isinstance(p, dict) for u in [p.get('url'), *(p.get('mirrors') or [])] if isinstance(u, str)] \
        + [d.get('url') for d in shown if isinstance(d, dict) and isinstance(d.get('url'), str)]
    if not any(needs_account(u) for u in every):
        return row
    out = dict(row)
    if parts:
        kept = [_part(p) for p in parts if isinstance(p, dict)]
        if any(p is None for p in kept):
            return None                    # a volume with no usable link: the way cannot give the whole file
        out['parts'] = kept
    if listed:
        usable = [u for u in listed if not needs_account(u)]
        if not usable and not parts:
            return None
        if usable:
            out['url'], out['mirrors'] = usable[0], usable[1:]
        elif parts:
            out['url'], out['mirrors'] = out['parts'][0]['url'], out['parts'][0]['mirrors']
    if shown:
        out['download_uris'] = [d for d in shown if not (isinstance(d, dict) and needs_account(d.get('url')))]
    left = [u for u in [out.get('url'), *(out.get('mirrors') or [])] if u] + [u for p in out.get('parts') or [] for u in [p.get('url'), *(p.get('mirrors') or [])] if u] \
        + [d.get('url') for d in out.get('download_uris') or [] if isinstance(d, dict) and d.get('url')]
    if not left:
        return None
    if isinstance(row.get('method_hosts'), list):
        hosts = {_host(u) for u in left}
        out['method_hosts'] = [h for h in row['method_hosts'] if not isinstance(h, str) or h.casefold() in hosts or not any(h.casefold() == name for name, _ in ACCOUNT_ONLY)]
    if 'method_uri_count' in row:
        out['method_uri_count'] = len(left) if not out.get('download_uris') else len(out['download_uris'])
    return out


def _links(rows):
    return [d for d in rows or [] if not (isinstance(d, dict) and needs_account(d.get('url')))]


def without_account_uris(row):
    """A way resolved at the click (its files in ``resolver_parts``, each with the hosts to try in order) without its
    account-only hosts: Bakery Cafe Simulator's archive lists drive.online-fix.me, pixeldrain and the upload server,
    and only the first two can give it. None when a file is left with no host."""
    parts = row.get('resolver_parts') if isinstance(row.get('resolver_parts'), list) else []
    shown = row.get('download_uris') if isinstance(row.get('download_uris'), list) else []
    every = [row.get('url')] + [d.get('url') for d in shown if isinstance(d, dict)] \
        + [u.get('url') for p in parts if isinstance(p, dict) for u in p.get('uris') or [] if isinstance(u, dict)]
    if not any(needs_account(u) for u in every):
        return row
    out = dict(row)
    if parts:
        out['resolver_parts'] = [{**p, 'uris': _links(p.get('uris'))} if isinstance(p, dict) else p for p in parts]
        if any(isinstance(p, dict) and not p['uris'] for p in out['resolver_parts']):
            return None
    if shown:
        out['download_uris'] = _links(shown)
    if needs_account(out.get('url')):
        left = [u.get('url') for p in out.get('resolver_parts') or [] if isinstance(p, dict) for u in p['uris'] if isinstance(u, dict)] \
            + [d.get('url') for d in out.get('download_uris') or [] if isinstance(d, dict)]
        out['url'] = next((u for u in left if isinstance(u, str) and u.strip()), '')
    if not out.get('url') and not out.get('resolver_parts') and not out.get('download_uris'):
        return None
    if 'method_uri_count' in row and shown:
        out['method_uri_count'] = len(out['download_uris'])
    return out


def usable_ways(rows):
    """The ways of a release with their account-only links taken out; the ways left with none are dropped."""
    kept = []
    for row in rows or []:
        kind = str(row.get('kind') or '').casefold() if isinstance(row, dict) else ''
        if kind in DIRECT_KINDS:
            cleaned = without_account_links(row)
        elif kind in RESOLVED_KINDS:
            cleaned = without_account_uris(row)
        else:
            cleaned = row                  # a torrent keeps what its source gave: its .torrent file needs no account
        if cleaned is not None:
            kept.append(cleaned)
    return kept


__all__ = ['ACCOUNT_ONLY', 'needs_account', 'usable_ways', 'without_account_links', 'without_account_uris']
