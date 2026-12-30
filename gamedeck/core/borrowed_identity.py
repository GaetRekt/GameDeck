"""The Steam identity an installed game borrows, for the interface to say when the account does not have it.

Measured on a console (Pico Park, a release whose multiplayer fix speaks to Steam): the game's
``OnlineFix.ini`` names another Steam application (``FakeAppId=324810``, a free game) and GameDeck launches the
game under that identity, as the fix expects. The account of the console did not have that application: the game
stopped on « Failed to initialize Steam. », in English, with nothing to say why. GameDeck knew the number.

Only the number and the game's title leave here. Whether the account has the application is Steam's to say: the
interface asks Steam's own library, nothing is asked of the network and nothing is added to the account.
"""
from .community_context import _text
from .presence_activity import _game


def borrowed_identity(app, app_id):
    """``{'known': False}`` unless this shortcut is one of GameDeck's games launched under a borrowed Steam AppID."""
    if type(app_id) is not int or not 0x80000000 <= app_id <= 0xffffffff:
        return {'known': False}
    game = _game(app, app_id)
    profile = game.get('onlinefix_profile') if isinstance(game, dict) else None
    if not isinstance(profile, dict) or profile.get('detected') is not True or profile.get('requires_steam') is not True:
        return {'known': False}
    from .package_origin import codex
    if codex(game):   # A CODEX edition's emulator borrows nothing from the Steam account
        return {'known': False}
    borrowed = profile.get('steam_appid')
    if type(borrowed) is not int or not 0 < borrowed < 0x80000000:
        return {'known': False}
    return {'known': True, 'steam_appid': borrowed, 'title': _text(game.get('title'), 120)}
