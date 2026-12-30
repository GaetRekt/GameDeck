"""The picture of a game, said with its presence so that a friends list can show it (agreed with DeckLink).

A social plugin sends what GameDeck announces to the player's friends, on other consoles. So only an address anyone
may fetch is given, never a path of this console and never an address of a source the player configured (it may carry
their access): `https`, one of the public image hosts below, no account, no port, no query, no fragment. A game whose
Steam page is known for sure also has Steam's own pictures, built from its AppID.

`capsule` is the upright picture (a cover), `header` the wide one. Either may be missing; with neither, nothing is said.
"""
from urllib.parse import urlsplit

HOSTS = ('images.igdb.com', 'steamcdn-a.akamaihd.net')
SUFFIXES = ('.steamstatic.com',)
STEAM = 'https://steamcdn-a.akamaihd.net/steam/apps'
MAX_URL = 300


def public_image(value):
    """The address without its query when it is one anyone may fetch, else ''."""
    if not isinstance(value, str) or len(value) > MAX_URL or any(not 32 < ord(char) < 127 or char in '@\\' for char in value):
        return ''     # (an address that names an account, or bends its own host with a backslash, is not read further)
    try:
        parts = urlsplit(value)
        host, port = (parts.hostname or '').lower(), parts.port
    except ValueError:
        return ''
    if parts.scheme != 'https' or port is not None:
        return ''
    if host not in HOSTS and not host.endswith(SUFFIXES):
        return ''
    path = parts.path
    return f'https://{host}{path}' if path.startswith('/') and len(path) > 1 and '..' not in path else ''


def artwork(game=None, store_appid=None):
    """`{'capsule': …, 'header': …}` with what is known; `{}` when nothing may be said."""
    art = game.get('artwork') if isinstance(game, dict) and isinstance(game.get('artwork'), dict) else {}
    capsule = public_image(art.get('cover')) or public_image(art.get('igdb_cover'))
    header = public_image(art.get('header'))
    if type(store_appid) is int and 0 < store_appid < 0x80000000:
        capsule = capsule or f'{STEAM}/{store_appid}/library_600x900.jpg'
        header = header or f'{STEAM}/{store_appid}/header.jpg'
    return {kind: url for kind, url in (('capsule', capsule), ('header', header)) if url}
