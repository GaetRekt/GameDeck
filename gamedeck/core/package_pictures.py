"""The pictures of a package of games: « Ninja Gaiden: Master Collection » wore the cover of NINJA GAIDEN Σ.

A collection, a pack or two names joined by « / » often carries the Steam number of one of its games, and the Catalogue drew
its cover and its wide picture from that number. The store's cards also give what the package's own releases show, IGDB's or
SteamGridDB's pictures: the interface shows those, unless Steam has a game of exactly that name (« … Master Collection
Version » is one). The catalogue's own record, and the pictures of a shortcut, do not change.
"""
import re
from collections import Counter

KINDS = ('cover', 'hero', 'header', 'logo')
# The same rules as the interface's (storeSourceFacts.packageTitle, packageArtwork)
_PACKAGE = re.compile(r'\s/\s|\b(?:pack|season pass|expansion pass|soundtrack|collection|anthology|compilation|bundle)\b', re.I)
_OWN = re.compile(r'^https://(?:images\.igdb\.com|(?:[\w-]+\.)*steamgriddb\.com)/', re.I)


def package_title(title):
    return bool(_PACKAGE.search(str(title or '')))


def package_pictures(game):
    """{kind: address}, each the one most of the releases give; {} for a game, an add-on, or a package whose pictures the
    player chose."""
    from .search_platforms import _add_on_release
    given = game.get('sources')
    releases = [source for source in given if isinstance(source, dict)] if isinstance(given, list) else []
    if not game.get('store_appid') or not package_title(game.get('title')) or game.get('artwork_manual') or not releases or all(map(_add_on_release, releases)):
        return {}
    given = {kind: Counter() for kind in KINDS}
    for source in releases:
        pictures = source.get('artwork')
        for kind in KINDS if isinstance(pictures, dict) else ():
            address = pictures.get(kind)
            if isinstance(address, str) and _OWN.match(address):given[kind][address] += 1
    return {kind: count.most_common(1)[0][0] for kind, count in given.items() if count}


__all__ = ['package_pictures', 'package_title']
