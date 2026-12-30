"""A method whose page is a container of links is given to a person as the pages the container lists.

« QR téléphone » sent the phone to the container's own page (PearCrypt), from which the person still had to find the
mirror and open it. The container is public and GameDeck reads it (direct_hoster_pearcrypt): the phone, or the console's
browser shown on the phone, opens the mirror's page at once — the page where the hoster asks for its verification
(mocha.my: a Cloudflare Turnstile before every download, read in its own code, never answered by
GameDeck). One step less for the person; nothing is answered for them.
"""
from .direct_hoster_pearcrypt import container_id, container_mirrors

MAX_PAGES = 4


def opened(variant, mirrors=container_mirrors):
    """The method with its container replaced by the pages of its mirrors; the method itself when it has none."""
    if not isinstance(variant, dict):
        return variant
    parts = [part for part in variant.get('resolver_parts') or [] if isinstance(part, dict)]
    if len(parts) != 1:
        return variant
    uris = [row for row in parts[0].get('uris') or [] if isinstance(row, dict)]
    page = str(parts[0].get('url') or (uris[0].get('url') if uris else '') or '')
    if not container_id(page):
        return variant
    listed = mirrors(page)
    if not listed:
        return variant
    count = len(listed[0])
    same = [mirror for mirror in listed if len(mirror) == count][:MAX_PAGES]   # mirrors that hold the same files, in the same order
    files = [{**parts[0], 'filename': same[0][index]['filename'] or parts[0].get('filename') or '', 'url': '',
              'uris': [{'url': mirror[index]['url']} for mirror in same]} for index in range(count)]
    return {**variant, 'resolver_parts': files}
