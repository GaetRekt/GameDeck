"""Which game of this console can join a server of the public directory, from the address alone.

A social plugin hands GameDeck the address a friend's game announced (event `deck-presence:join`). Nothing else it
says is believed: the public directory tells which client the server belongs to, and the associations of this
console tell which game, if any, runs that client. The join itself stays `community_join.join`.
"""
from . import community_join as cj
from .i18n import tr

NO_GAME = 'Aucun jeu de cette console ne peut rejoindre ce serveur : associer d’abord ce jeu à son launcher.'
SEVERAL = 'Plusieurs jeux de cette console correspondent à ce serveur : le rejoindre depuis l’écran Launchers.'


def listed(service, where):
    if not isinstance(where, str) or not cj.ADDRESS.fullmatch(where):
        raise ValueError(tr('Adresse de serveur invalide', 'Invalid server address'))
    known = next((row for row in cj.directory(False) if row['address'] == where), None)
    if known is None:  # A server opened since the last reading: one fresh reading, no more.
        known = next((row for row in cj.directory(True) if row['address'] == where), None)
    if known is None:  # Not one of the launcher's directory: one of a game whose own masters list it?
        from . import community_join_cb, community_join_standalone
        other = community_join_cb.find(service, where) or community_join_standalone.find(service, where)
        if other is None:
            raise ValueError(tr('Serveur absent de la liste publique lue par le Catalogue : il a fermé, ou son jeu n’est pas de ceux que le Catalogue sait rejoindre.', 'Server missing from the public list the Catalog reads: it closed, or its game is not one the Catalog can join.'))
        if other[2]['password'] or other[2]['reason']:
            raise ValueError(tr('Ce serveur ne se rejoint pas d’ici (mot de passe, autre version du jeu, ou serveur qui ne répond pas aux connexions).', 'This server cannot be joined from here (password, another version of the game, or a server that does not answer connections).'))
        return {'ok': True, 'pair_id': other[0], 'mode': other[1], 'address': where, 'name': other[2]['name'],
                'full': bool(other[2]['max']) and other[2]['players'] + other[2]['bots'] >= other[2]['max']}
    if known['password']:
        raise ValueError(tr('Ce serveur demande un mot de passe : le rejoindre depuis le jeu.', 'This server asks for a password: join it from the game.'))
    pairs = []
    for pid, row in sorted(service.store.load().items()):
        if not isinstance(row, dict) or row.get('launcher_id') != 'plutonium':
            continue
        try:
            keys = cj._association(service, pid)[1]
        except (ValueError, OSError, TypeError, KeyError):
            continue
        if known['game'] in keys:
            pairs.append((pid, keys[known['game']]))
    if not pairs:
        raise ValueError(tr(NO_GAME, 'No game of this console can join this server: first associate the game with its launcher.'))
    if len(pairs) > 1:
        raise ValueError(tr(SEVERAL, 'Several games of this console match this server: join it from the Launchers screen.'))
    revision = cj._revision(cj._client(service))
    if revision is not None and known['revision'] not in (None, revision):
        raise ValueError(tr('Ce serveur demande une autre version du client : le mettre à jour.', 'This server asks for another version of the client: update the launcher.'))
    return {'ok': True, 'pair_id': pairs[0][0], 'mode': pairs[0][1], 'address': where, 'name': known['name'],
            'full': bool(known['max']) and known['players'] >= known['max']}
