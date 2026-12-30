"""The password a source publishes beside a link to a protected container.

GameSourceHub carries it on the link itself (`uris[].link_access`, contract 1): `purpose: container_access`,
`status: provided`, `value`, for that exact address and no other. It is what any visitor reads on the source's page.
GameDeck shows it to the person on the page where they pass the step, and writes it in the page when they ask;
it is never logged, and never used for another link.
"""


def public_access(raw, url, inherited=None):
    """`{'purpose': 'container_access', 'password': …}` for this very link, else None. The key is named so that
    GameDeck's redaction of diagnostics and reports hides it like any other password.

    `inherited`: the method or candidate the link belongs to — its declaration counts only when it names this address."""
    for holder, exact in ((raw, False), (inherited, True)):
        access = (holder.get('link_access') or holder.get('linkAccess')) if isinstance(holder, dict) else None
        if not isinstance(access, dict) or access.get('status') != 'provided' or access.get('purpose') != 'container_access':
            continue
        value, target = access.get('value'), access.get('targetUrl')
        if not isinstance(value, str) or not 1 <= len(value) <= 256 or not value.isprintable():
            continue
        if access.get('scope') not in (None, '', 'exact_uri') or (target != url if exact else target not in (None, '', url)):
            continue
        return {'purpose': 'container_access', 'password': value}
    return None


def passwords(method):
    """`{page address: password}` for the links of a method that carry one."""
    found = {}
    rows = method if isinstance(method, dict) else {}
    parts = [part for part in rows.get('resolver_parts') or [] if isinstance(part, dict)]
    for holder in parts or [rows]:
        for uri in [holder, *(holder.get('uris') or holder.get('download_uris') or [])]:
            access = uri.get('link_access') if isinstance(uri, dict) else None
            if isinstance(access, dict) and access.get('purpose') == 'container_access' and isinstance(access.get('password'), str) and isinstance(uri.get('url'), str):
                found[uri['url']] = access['password']
    return found
