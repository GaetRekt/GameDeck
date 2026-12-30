"""« Jouer via <launcher> » on the base game's page: the launcher shortcuts this Steam account already has for a game.

A game played through a community launcher has two entries in Steam — the game, and « · Plutonium ». The first gets a button that runs the second, and nothing else (no collection). This reads the
saved associations only: nothing is checked on disk, generated or repaired here. The button runs a shortcut that
exists, and that shortcut controls its own files when it starts, exactly as it does from its own page.
"""
import re

from .community_profiles import profile_by_id
from .i18n import tr

MAX = 2


def plays(service, game_id, account_id):
    if not isinstance(game_id, str) or not game_id or len(game_id) > 2048:
        raise ValueError(tr('Identité du jeu invalide', 'Invalid game identity'))
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff:
        raise ValueError(tr('Compte Steam actif requis', 'Active Steam account required'))
    items = []
    for pid, saved in sorted(service.cb._state().items()):
        if not isinstance(saved, dict) or saved.get('game_id') != game_id or not re.fullmatch(r'community-[0-9a-f]{24}', str(pid)):
            continue
        shortcuts = saved.get('shortcuts') if isinstance(saved.get('shortcuts'), dict) else {}
        app_id, profile = shortcuts.get(str(account_id)), profile_by_id(saved.get('launcher_id'))
        if profile and type(app_id) is int and 0x80000000 <= app_id <= 0xffffffff:
            items.append({'pair_id': pid, 'launcher_id': profile['id'], 'name': profile['name'], 'app_id': app_id})
    return {'ok': True, 'items': items[:MAX], **({'through': True} if items and _own_start_fails(service, game_id) else {})}


def _own_start_fails(service, game_id):
    """This game's own « Jouer » is known not to start it (domains.own_start): its page then runs the launcher."""
    try:
        app = getattr(service, 'app', None)
        if app is None:
            return False
        from ..domains.own_start import fails
        return fails(app, app.library.get(game_id))
    except Exception:
        return False


def plays_any(service, game_id):
    """The launcher shortcuts of a game whatever the Steam account, for the « arrêt anormal » window.

    Seen on a console: the « Jouer » of Call of Duty: Modern Warfare 2, Modern Warfare 3,
    Black Ops and Black Ops II stops within three seconds (codes 173 and 53) — these games start by their launcher,
    whose button stands beside. The window that opens then offers that launcher first. The backend does not know
    which account is signed in when a session ends: every account's shortcut is given and the window keeps the ones
    Steam really has."""
    items = []
    if not isinstance(game_id, str) or not game_id or len(game_id) > 2048:
        return items
    for pid, saved in sorted(service.cb._state().items()):
        if not isinstance(saved, dict) or saved.get('game_id') != game_id or not re.fullmatch(r'community-[0-9a-f]{24}', str(pid)):
            continue
        shortcuts = saved.get('shortcuts') if isinstance(saved.get('shortcuts'), dict) else {}
        app_ids = sorted({app_id for app_id in shortcuts.values() if type(app_id) is int and 0x80000000 <= app_id <= 0xffffffff})[:8]
        profile = profile_by_id(saved.get('launcher_id'))
        if profile and app_ids:
            items.append({'pair_id': pid, 'name': profile['name'], 'app_ids': app_ids})
    return items[:MAX]


def for_stop(app, game):
    """`plays_any` for the game that has just stopped; never raises, [] for a game without a launcher."""
    try:
        from .community_access import service_for
        return plays_any(service_for(app), game.get('id')) if isinstance(game, dict) and getattr(app, '_community_mutation_lock', None) is not None else []
    except Exception:
        return []


def offers(service, game_id):
    """The launchers this installed game could be played through and is not associated with yet.

    The « Launchers » rubric
    could be found neither from GameDeck's home nor from the game's page. The game's page gets one button per launcher
    that is ready for it, which opens that rubric. One game is looked at, as the launchers' own page does for all of
    them; nothing is prepared, downloaded or written here."""
    if not isinstance(game_id, str) or not game_id or len(game_id) > 2048:
        raise ValueError(tr('Identité du jeu invalide', 'Invalid game identity'))
    from pathlib import Path
    from .community_candidates import candidates
    from .community_profiles import PROFILES, binding_stamp, pair_id, same_client
    game = service.app.library.get(game_id)
    if not isinstance(game, dict):
        return {'ok': True, 'items': []}
    entries, state, items = service.app.catalog.get_many([game.get('catalog_id')]), service.cb._state(), []
    for profile in PROFILES:
        if not profile.get('configurable') or profile.get('standalone'):
            continue
        try:
            if profile['id'] == 'cb-launcher':
                from .community_cb_candidates import candidates as cb_candidates
                rows = cb_candidates(service.cb, [game], entries)
            elif profile['id'] == 'plutonium':
                rows = service.plutonium.candidates([game], entries)
            else:
                rows = candidates(service.app, profile, [game], entries)
                for row in rows:
                    saved = state.get(pair_id(profile['id'], row['game_id'])) or {}
                    row['associated'] = bool(saved and saved.get('binding') == binding_stamp(game) and row['ready']
                                             and same_client(saved.get('client_identity'), Path(game['install_dir']), profile))
        except (OSError, ValueError, KeyError, TypeError):
            continue        # a launcher that cannot be read for this game offers nothing; its own page says why
        row = next((row for row in rows if isinstance(row, dict) and row.get('game_id') == game_id), None)
        # Also while Plutonium waits for its first sign-in — « Préparer les parties en ligne » goes on from there
        if row and row.get('ready') is True and (not row.get('associated') or row.get('client_ready') is False):
            items.append({'launcher_id': profile['id'], 'name': profile['name']})
    return {'ok': True, 'items': items[:MAX]}


def shortcuts(service, account_id):
    """The launcher shortcuts of one Steam account. There is no page per launcher, only
    the « Jouer via » button on the game's page: the frontend hides these shortcuts from the library, the button still
    runs them."""
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff:
        raise ValueError(tr('Compte Steam actif requis', 'Active Steam account required'))
    ids, cards = set(), []
    for pid, saved in sorted(service.cb._state().items()):
        if not isinstance(saved, dict) or not re.fullmatch(r'community-[0-9a-f]{24}', str(pid)):
            continue
        app_id = (saved.get('shortcuts') if isinstance(saved.get('shortcuts'), dict) else {}).get(str(account_id))
        if type(app_id) is not int or not 0x80000000 <= app_id <= 0xffffffff:
            continue
        if saved.get('standalone') is True:
            # A standalone client has no base game: its shortcut is the game's own entry, kept in the library.:
            # the words of its drawn card, so that a card of an older design is drawn again in the console's one card.
            card = _standalone_card(saved)
            if card:
                cards.append({'app_id': app_id, **card})
            continue
        ids.add(app_id)
    return {'ok': True, 'app_ids': sorted(ids)[:64], 'standalone': cards[:64]}


def _standalone_card(saved):
    from . import community_standalone_recipes as recipes
    try:
        recipe = recipes.content(saved.get('content'))
    except (KeyError, TypeError, ValueError):
        return None
    profile = next((p for p in recipes.STANDALONE_PROFILES if p['id'] == recipe.get('launcher')), None)
    from .artwork_fit import STANDALONE_STEAM   # a content that is a Steam game wears its official pictures
    steam = {'steam_appid': STANDALONE_STEAM[recipe['key']]} if recipe and recipe.get('key') in STANDALONE_STEAM else {}
    return {'title': str(recipe.get('title') or ''), 'client': str((profile or {}).get('name') or ''), **steam} if recipe else None
