"""A tile's cover from a picture house the interface shows.

The interface draws a game's pictures only from IGDB, SteamGridDB and Steam (storeGameModel.ts, `GAME_PICTURE_HOSTS`).
« The Legend of Zelda: Tears of the Kingdom » kept as its cover the picture one release page gave, on an image host
outside those: the tile dropped it and showed its wide picture in the cover's place. The cover its releases give from
one of those houses is taken then, the one most of them give; without one, the cover stays as it was.
"""
from collections import Counter
import re
from urllib.parse import urlsplit

_HOSTS = re.compile(r'(?:^|\.)(?:images\.igdb\.com|steamgriddb\.com|steamstatic\.com|steampowered\.com|steamcdn-a\.akamaihd\.net)$', re.I)


def shown(address) -> bool:
    """True for an address the interface draws (http(s), or one that begins with //)."""
    text = str(address or '').strip()
    try:
        parts = urlsplit(text if '://' in text or text.startswith('//') else '//' + text)
    except ValueError:
        return False
    return parts.scheme in ('', 'http', 'https') and bool(parts.hostname) and bool(_HOSTS.search(parts.hostname))


def card_cover(row) -> str:
    art = row.get('artwork') if isinstance(row, dict) and isinstance(row.get('artwork'), dict) else {}
    cover = str(art.get('cover') or '')
    if not cover or shown(cover):
        return cover
    given = Counter()
    for source in row.get('sources') if isinstance(row.get('sources'), list) else []:
        pictures = source.get('artwork') if isinstance(source, dict) else None
        address = pictures.get('cover') if isinstance(pictures, dict) else None
        if isinstance(address, str) and shown(address):
            given[address] += 1
    return given.most_common(1)[0][0] if given else cover
