"""What the Launchers screen lists: each profile and its games — base games of the library, or a standalone client's
contents (« Installer »). Extracted from community_launchers for the standalone clients ."""
from pathlib import Path

from .community_candidates import candidates
from .community_profiles import PROFILES, shown, pair_id, binding_stamp, same_client


def listing(service):
    games = service.app.library.list()
    entries = service.app.catalog.get_many([g.get('catalog_id') for g in games])
    state = service.cb._state()
    items = []
    for profile in PROFILES:
        if profile.get('standalone'):
            rows = service.standalone.candidates(profile)
        elif profile['id'] == 'cb-launcher':
            from .community_cb_candidates import candidates as cb_candidates
            rows = cb_candidates(service.cb, games, entries)
        elif profile['id'] == 'plutonium':
            rows = service.plutonium.candidates(games, entries)
        else:
            rows = candidates(service.app, profile, games, entries)
            for row in rows:
                saved = state.get(pair_id(profile['id'], row['game_id'])) or {}
                game = next(g for g in games if g.get('id') == row['game_id'])
                row['associated'] = bool(saved and saved.get('binding') == binding_stamp(game) and row['ready']
                                         and same_client(saved.get('client_identity'), Path(game['install_dir']), profile))
        items.append({k: v for k, v in shown(profile).items() if k not in {'markers', 'client_files', 'store_appids'}} | {'games': rows})
    return {'ok': True, 'contract_version': 1, 'items': items}
