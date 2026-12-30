"""What GameDeck says of one of its games to a social plugin (event contract with DeckLink).

The frontend sends it in a ``deck-presence:update`` event when Steam starts or stops a game, when a launcher's
wrapper receives its mode, and in answer to ``deck-presence:request`` — never on a timer. Identities only, as in
the launcher context: never a path, a prefix, a command line, a session or a download address. Joinability is
never « ready » here: a consumer confirms it with one call when it needs it. `artwork` is the game's picture
at a public address, when one is known (`presence_artwork`).
"""
from .community_context import _text
from .presence_artwork import artwork
from .i18n import tr


def _game(app, app_id):
    """The installed game whose Steam shortcut has this AppID, by the catalogue's own index."""
    entry = app.catalog.by_appid(app_id)
    game = app.library.get(entry.get('installed_game_id')) if isinstance(entry, dict) and isinstance(entry.get('installed_game_id'), str) else None
    return game if isinstance(game, dict) and game.get('catalog_id') == entry.get('id') else None


def activity(app, launcher_context, app_id):
    """``{'known': False}`` for an app that is not GameDeck's, else ``{'known': True, 'activity': {...}}``."""
    if type(app_id) is not int or not 0 < app_id <= 0xffffffff:
        return {'known': False}
    found = launcher_context(app_id) if app_id >= 0x80000000 else None
    if isinstance(found, dict) and found.get('found') is True:
        base, played = found.get('base_game') or {}, found.get('mode_played') or {}
        reason = tr('Joué via ', 'Played via ') + found['launcher']['name'] + (' · ' + played['label'] if played.get('label') else '')
        art = artwork(None, base.get('store_appid'))
        # The whole context, as ``get_community_launcher_context`` gives it: a consumer reads both with the same code.
        return {'known': True, 'activity': {
            'game': _text(base.get('title'), 120), 'joinability': 'unavailable', 'joinReason': reason[:160],
            'launcherInfo': found, 'serverInfo': found.get('server'), **({'artwork': art} if art else {}),
            'releaseInfo': {'version': _text(base.get('version'), 80), 'source': '', 'release': ''}}}
    game = _game(app, app_id)
    if game is None:
        return {'known': False}
    from .lobby_identity import steam_identity
    entry = app.catalog.by_appid(app_id)
    identity = steam_identity(game, entry)
    art = artwork(game, entry.get('store_appid') if isinstance(entry, dict) and not entry.get('identity_unreliable') else None)
    return {'known': True, 'activity': {
        'game': _text(game.get('title'), 120), 'joinability': 'unknown', 'joinReason': '', 'launcherInfo': None, 'serverInfo': None,
        # Under which Steam identity the game plays, when it is not its own: what a lobby of that game is joined by.
        **({'steamIdentity': identity} if identity else {}), **({'artwork': art} if art else {}),
        'releaseInfo': {'version': _text(game.get('version'), 80), 'source': _text(game.get('origin_source'), 48), 'release': ''}}}


def first_activity(app, launcher_context, app_ids):
    """The first of these apps that is one of GameDeck's games, with its AppID: one call for a request made while
    several apps run (eight at most are looked at)."""
    for app_id in (app_ids[:8] if isinstance(app_ids, list) else []):
        found = activity(app, launcher_context, app_id)
        if found.get('known'):
            return {**found, 'app_id': app_id}
    return {'known': False}
