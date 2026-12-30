"""How a community client (Plutonium, CB Launcher) starts a game, read-only, for a program beside GameDeck.

A program that starts a game at two (SplitDeck) needs a stable description of the community client and of the
base game, so that its adapter carries no path of its own (World at War through the official Plutonium client,
for example).

Everything here is read through the association service's own read-only path (`runtime_game`: no download, no wrapper
written, no repair) and the launch descriptor of the derived game (`launch_descriptor.describe`). No account, token or
client setting is read or returned.

`client.bootstrapper` named `plutonium.exe`, the client's updater and window, not the program a
direct LAN start runs. v2: `updater` is `plutonium.exe`, `bootstrapper` is `bin/plutonium-bootstrapper-win32.exe` once
the client has fetched it ('' before), never a link.
"""
import os
import stat
from pathlib import Path
from .i18n import tr

CONTRACT = 'gamedeck-community-launch-v2'
DIRECT = ('bin', 'plutonium-bootstrapper-win32.exe')
OWNERS = ('plutonium', 'cb', 'standalone')   # standalone: a client without a base game 


def describe_pair(app, lock, pair_id):
    from .community_access import service_for
    from .launch_descriptor import describe
    launchers = service_for(app, lock)
    for owner in OWNERS:
        service = getattr(launchers, owner, None)
        if service is None:
            continue
        try:
            derived = service.runtime_game(pair_id)
        except (ValueError, OSError, TypeError, KeyError):
            continue
        out = {'contract': CONTRACT, 'pair_id': pair_id, 'launcher': owner, 'game': describe(app.steam, derived)}
        if owner == 'plutonium':
            out.update(_plutonium(service, pair_id, derived))
        return {'ok': True, 'descriptor': out}
    return {'ok': False, 'code': 'not-found', 'error': tr('Association du client introuvable.', 'Community launcher association not found.')}


def _plutonium(service, pair_id, derived):
    row = service._state().get(pair_id) or {}
    game, selected = service._base(row.get('game_id'))
    return {
        'base': {'game_id': game.get('id'), 'title': str(game.get('title') or ''), 'code': selected['code'],
                 'install_root': selected['install_root'], 'path_key': selected['path_key'],
                 'modes': [{'id': m['id'], 'label': m['label'], 'key': m['key']} for m in selected['modes']]},
        'client': {'dir': str(derived.get('install_dir') or ''), 'updater': str(derived.get('executable') or ''),
                   'bootstrapper': _direct(derived.get('install_dir')),
                   'ready': bool(row.get('client_ready')), 'prefix': str(derived.get('prefix') or '')},
    }


def _direct(client_dir):
    """The client's own bootstrapper, a regular file under its folder; '' when absent or not a plain file."""
    if not client_dir:
        return ''
    path = Path(str(client_dir)).joinpath(*DIRECT)
    try:
        return str(path) if stat.S_ISREG(os.lstat(path).st_mode) else ''
    except OSError:
        return ''
