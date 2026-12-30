"""How a library game is really started, read-only, for a program that works beside GameDeck (core/launch_descriptor)."""
from .common import to_thread as _t
from ..core.i18n import tr


class LaunchDescriptorRpcMixin:
    def _sync_launch_descriptor(self, game_id):
        from ..core.launch_descriptor import describe
        game = self.app.library.get(game_id or '')
        if not game:
            return {'ok': False, 'code': 'not-found', 'error': tr('Jeu introuvable dans la bibliothèque du Catalogue.', 'Game not found in the Catalog library.')}
        return {'ok': True, 'descriptor': describe(self.app.steam, game)}

    def _sync_game_programs(self, game_id):
        from ..core.executable_choice import programs
        game = self.app.library.get(game_id or '')
        return programs(game) if game else {'ok': False, 'code': 'not-found', 'error': tr('Jeu introuvable dans la bibliothèque du Catalogue.', 'Game not found in the Catalog library.'), 'items': []}

    async def get_game_programs(self, game_id: str):
        """What `set_game_executable` accepts for this game — the programs of its own folder."""
        if self.app is None:
            return {'ok': False, 'code': 'backend-unavailable', 'error': self._backend_unavailable()['error'], 'items': []}
        return await _t(self._sync_game_programs, game_id)

    def _sync_forget_proton(self, game_id):
        """What GameDeck learnt of the Proton generations that start this game is forgotten."""
        from ..core.proton_generation import MEMORY
        game = self.app.library.get(game_id or '')
        if not game:
            return {'ok': False, 'code': 'not-found', 'error': tr('Jeu introuvable dans la bibliothèque du Catalogue.', 'Game not found in the Catalog library.')}
        self.app.library.merge(game['id'], {MEMORY: {}})
        self.app.restage(self.app.library.get(game['id']) or game)
        return {'ok': True}

    async def forget_proton_learning(self, game_id: str):
        if self.app is None:
            return {'ok': False, 'code': 'backend-unavailable', 'error': self._backend_unavailable()['error']}
        return await _t(self._sync_forget_proton, game_id)

    async def get_community_launch_descriptor(self, pair_id: str):
        """How a community client starts its base game, read-only (core/community_launch_descriptor)."""
        if self.app is None:
            return {'ok': False, 'code': 'backend-unavailable', 'error': self._backend_unavailable()['error']}
        from ..core.community_launch_descriptor import describe_pair
        return await _t(describe_pair, self.app, getattr(self, '_game_mutation_lock', None), pair_id)

    async def get_launch_descriptor(self, game_id: str):
        if self.app is None:
            return {'ok': False, 'code': 'backend-unavailable', 'error': self._backend_unavailable()['error']}
        return await _t(self._sync_launch_descriptor, game_id)

    def _sync_account_sign_ins(self):
        from ..core.account_sign_in import pending, runtime_dir, waiting
        steam = self.app.steam
        if not waiting(runtime_dir(steam)):   # No request file, no read of the library (every 8 s, in game too)
            return {'ok': True, 'items': []}
        games = {steam._runtime_key(g): g for g in self.app.library.list() if isinstance(g, dict)}
        titles = {key: (str(g.get('id') or ''), str(g.get('title') or '')) for key, g in games.items()}
        rows = pending(runtime_dir(steam), titles)
        for row in rows:   # A game without a window; the sentence names an EOSAuthWrapper edition
            if row.get('no_window'):
                from ..core.launch_descriptor_notes import no_window_hint
                row['hint'] = no_window_hint(games.get(row['key']))
                from ..core.launch_causes import for_game, sentence   # What its logs already tell
                said = sentence(for_game(self.app, games.get(row['key'])))
                if said:
                    row['hint'] += ' ' + said
        return {'ok': True, 'items': rows}

    async def get_account_sign_ins(self):
        """Epic device sign-ins a game waits for, for the QR card (core/account_sign_in). The address is never logged."""
        if self.app is None:
            return {'ok': False, 'code': 'backend-unavailable', 'error': self._backend_unavailable()['error'], 'items': []}
        return await _t(self._sync_account_sign_ins)

    async def dismiss_account_sign_in(self, key: str):
        if self.app is None:
            return {'ok': False, 'code': 'backend-unavailable', 'error': self._backend_unavailable()['error']}
        from ..core.account_sign_in import dismiss, runtime_dir
        return await _t(dismiss, runtime_dir(self.app.steam), key)
