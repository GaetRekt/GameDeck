"""A game that plays online through Steam's lobbies under a borrowed identity, said to a friend's console.

Two consoles join each other's game through DeckLink for games whose multiplayer
fix speaks to Steam. Measured on a console (Stick Fight): once the game has opened a lobby, the
Steam client knows it for the local player, under the borrowed AppID. One console announces that lobby; the other
finds its own installed copy of the same game and asks Steam to join.

Identities only: the borrowed AppID and the official store AppID of the game. No account, no address, no path.
"""
from .catalog import normalize_title
from .community_context import _text


def _borrowed(game):
    profile = game.get('onlinefix_profile') if isinstance(game, dict) else None
    if not isinstance(profile, dict) or profile.get('detected') is not True or profile.get('requires_steam') is not True:
        return 0
    from .package_origin import codex
    if codex(game):   # A CODEX edition opens no Steam lobby for a friend
        return 0
    appid = profile.get('steam_appid')
    return appid if type(appid) is int and 0 < appid < 0x80000000 else 0


def _store_appid(entry):
    appid = entry.get('store_appid') if isinstance(entry, dict) else None
    return appid if type(appid) is int and 0 < appid < 0x80000000 else 0


def steam_identity(game, entry):
    """``{'borrowed': 480, 'store_appid': 674940}`` for a game launched under another application's identity, else None."""
    borrowed = _borrowed(game)
    return {'borrowed': borrowed, 'store_appid': _store_appid(entry)} if borrowed else None


def find_lobby_game(app, borrowed, store_appid, title):
    """This console's own copy of the game a friend plays: same borrowed identity, and the same game — by its official
    store AppID when both consoles know it, by its title otherwise. ``{'known': False}`` when there is none."""
    if type(borrowed) is not int or not 0 < borrowed < 0x80000000 or type(store_appid) is not int or not 0 <= store_appid < 0x80000000:
        return {'known': False}
    wanted = normalize_title(title) if isinstance(title, str) and title.strip() and len(title) <= 240 else ''
    if not store_appid and not wanted:
        return {'known': False}
    by_title = None
    for game in app.library.list()[:2000]:
        if _borrowed(game) != borrowed or not isinstance(game.get('catalog_id'), str):
            continue
        entry = app.catalog.get(game['catalog_id'])
        if not isinstance(entry, dict) or entry.get('installed_game_id') != game.get('id'):
            continue
        shortcut = entry.get('steam_appid')
        if type(shortcut) is not int or not 0x80000000 <= shortcut <= 0xffffffff:
            continue
        found = {'known': True, 'app_id': shortcut, 'title': _text(game.get('title') or entry.get('title'), 120)}
        own = _store_appid(entry)
        if store_appid and own:
            if own == store_appid:
                return found
            continue  # two different games of the store under the same borrowed identity
        if wanted and by_title is None and wanted in {normalize_title(str(game.get('title') or '')), normalize_title(str(entry.get('title') or ''))}:
            by_title = found
    return by_title or {'known': False}
