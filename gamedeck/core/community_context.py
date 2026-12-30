"""Read-only public context of a community-launcher shortcut, for social consumers (DeckLink).

Identities and capabilities only: never a path, prefix, command line, session or download URL.
Installed, signed in, online and in a match are different states; this reports the first only.
"""
from .community_profiles import binding_stamp, pair_id, profile_by_id

CONTRACT_VERSION = 1
_NONE = {'ok': True, 'contract_version': CONTRACT_VERSION, 'found': False}


def _text(value, limit):
    return value[:limit] if isinstance(value, str) else ''


def _modes(row):
    plan = row.get('launch_modes')
    rows = plan.get('modes') if isinstance(plan, dict) else None
    if not isinstance(rows, list):
        return []
    return [{'id': _text(m.get('id'), 64), 'label': _text(m.get('label'), 120)}
            for m in rows[:16] if isinstance(m, dict) and _text(m.get('id'), 64)]


def _server(row):
    """Last public server GameDeck was asked to join through this association (address from the public directory)."""
    last = row.get('last_join')
    if not isinstance(last, dict) or type(last.get('at')) is not int:
        return None
    return {'address': _text(last.get('address'), 21), 'name': _text(last.get('name'), 80), 'map': _text(last.get('map'), 40),
            'gametype': _text(last.get('gametype'), 24), 'mode': _text(last.get('mode'), 64), 'requested_at': last['at'],
            # Counts as listed by the public directory when the request was made, not a live reading.
            'players': last['players'] if type(last.get('players')) is int and 0 <= last['players'] <= 128 else None,
            'max': last['max'] if type(last.get('max')) is int and 0 < last['max'] <= 128 else None}


def _played(app, pid, row):
    """The mode last handed to this association's wrapper since the backend started: what was asked for at launch,
    not a session observed. With two game modes (Black Ops: multiplayer, zombies) nothing else says which one runs."""
    requests = getattr(getattr(app, 'launch_modes', None), 'requests', None)
    last = getattr(requests, 'played', {}).get(pid)
    if not isinstance(last, dict) or type(last.get('at')) is not int:
        return None
    mode = next((m for m in _modes(row) if m['id'] == last.get('id')), None)
    return {'id': mode['id'], 'label': mode['label'], 'requested_at': last['at']} if mode else None


def context(app, state, app_id):
    """Association owning this exact shortcut AppID, or found=False. No repair, no download."""
    if type(app_id) is not int or not 0x80000000 <= app_id <= 0xffffffff or not isinstance(state, dict):
        return dict(_NONE)
    owners = [(pid, row) for pid, row in state.items() if isinstance(row, dict)
              and isinstance(row.get('shortcuts'), dict) and app_id in row['shortcuts'].values()]
    if len(owners) != 1:
        return dict(_NONE)
    pid, row = owners[0]
    profile = profile_by_id(row.get('launcher_id'))
    game = app.library.get(row.get('game_id')) if isinstance(row.get('game_id'), str) else None
    if not profile or not isinstance(game, dict) or pair_id(profile['id'], game.get('id')) != pid:
        return dict(_NONE)
    entry = app.catalog.get_many([game.get('catalog_id')]).get(game.get('catalog_id')) or {}
    reliable = entry.get('installed_game_id') == game.get('id') and not entry.get('identity_unreliable')
    store = entry.get('store_appid') if reliable and type(entry.get('store_appid')) is int else None
    current = row.get('binding') == binding_stamp(game)
    return {'ok': True, 'contract_version': CONTRACT_VERSION, 'found': True, 'pair_id': pid,
            'launcher': {'id': profile['id'], 'name': _text(profile.get('name'), 120)},
            'base_game': {'title': _text(game.get('title'), 200), 'version': _text(game.get('version'), 100),
                          'canonical_game_id': _text(entry.get('canonical_game_id'), 200) if reliable else '',
                          'store_appid': store},
            # A changed base game must be reconfigured before its modes can be trusted.
            'current': current, 'modes': _modes(row) if current else [], 'mode_played': _played(app, pid, row) if current else None,
            'client_ready': bool(row.get('client_ready')) if 'client_ready' in row else None,
            # GameDeck never observes a session: `server` is what was requested, not proof of presence, and never an invitation by itself.
            'signed_in': None, 'joinable': False, 'server': _server(row) if current else None}
