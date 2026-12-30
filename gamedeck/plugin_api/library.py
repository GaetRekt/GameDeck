"""Decky RPC surface grouped by domain.

Methods intentionally keep their historical names/signatures so the frontend and
third-party tooling do not observe the internal split.
"""
from ..core.textsafe import is_file; from ..core.i18n import tr  # never raises: Python 3.11 does on a name that is too long
from ..core.catalog_browse import browse_catalog_page_live, browse_catalog_facets, browse_catalog_letters
from ..core.gsh_discovery_client import query_pc_discovery as query_discovery, resolve_discovery_entry
from ..core.gsh_discovery_installed import query_discovery_live
from .common import to_thread as _t
from .library_launch import launch_library_game

def localized_game_presentation(*args):
    from ..core.steam_localized_metadata import localized_game_presentation as call
    return call(*args)

class LibraryRpcMixin:
    async def get_steam_localized_metadata(self, app_id: int = 0, language: str = 'english', cc: str = ''): return await _t(localized_game_presentation, self.app, app_id, language, cc)

    async def get_gsh_discovery(self, kind: str = 'capabilities', options: dict = None):
        return {'ok': False, 'fallback': True} if self.app is None else await _t(query_discovery_live, query_discovery, self.app, kind, options)

    async def resolve_gsh_discovery_entry(self, game_id: str = '', store_appid: int = 0, expected_title: str = ''):
        return None if self.app is None else await _t(resolve_discovery_entry, self.app, game_id, store_appid, expected_title)

    async def prepare_gsh_discovery_install(self, game_id: str = '', expected_title: str = ''):
        from ..core.gsh_discovery_install import prepare_discovery_install
        return self._backend_unavailable() if self.app is None else await _t(prepare_discovery_install,self.app,game_id,expected_title)

    async def get_catalog_browse_page(self, query: str = '', offset: int = 0, limit: int = 36, state: str = 'all', include_stale: bool = True, provider: str = 'all', category: str = 'all', sort: str = ''):
        if self.app is None:
            return {'ok': False, 'index_ready': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet'), 'items': [], 'total': 0}
        page = await _t(browse_catalog_page_live, self.app.catalog, self.app.library, query, offset, limit, state, include_stale, provider, category, sort); from ..core.identity_platforms import ask_later; from ..core.search_platforms import mark_borrowed; ask_later(self.app); await _t(mark_borrowed, self.app, page.get('items') if isinstance(page, dict) else None); return page   # The identities the cards wished to know, asked in the background

    async def get_catalog_browse_facets(self): return {'ok': False, 'genres': []} if self.app is None else await _t(browse_catalog_facets, self.app.catalog)
    async def get_catalog_browse_letters(self, query: str = '', state: str = 'all', include_stale: bool = True, provider: str = 'all', category: str = 'all'): return {'ok': False, 'letters': {}} if self.app is None else await _t(browse_catalog_letters, self.app.catalog, query, state, include_stale, provider, category)

    async def search(self, query: str): return await self.app.search(query)

    async def get_library(self): from ..core.library_store_appid import library_rows; return [] if self.app is None else await _t(library_rows, self.app)  # With store_appid

    async def get_game(self, game_id: str): return await _t(self.app.library.shown, game_id or '')

    async def get_variants(self, provider_id: str, game_id: str, source_hint=None): return await self.app.providers.variants(provider_id, game_id, source_hint)
    async def get_variants_detailed(self, provider_id: str, game_id: str, source_hint=None, force: bool=False): return await self.app.providers.variants_detailed(provider_id, game_id, source_hint, force, nonblocking=True)

    def _sync_get_steam_shortcut_payload(self, game_id: str):
        g = self.app.library.get(game_id)
        return self.app.steam.payload(g) if g else {'ok': False, 'error': 'Not found'}

    def _sync_set_steam_appid(self, game_id: str, app_id: int):
        with self._game_mutation_lock:
            try:
                n = int(app_id)
            except (TypeError, ValueError):
                return {'ok': False, 'error': tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
            if n <= 0:
                return {'ok': False, 'error': tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
            return self.app.library.merge(game_id, {'steam_appid': n})

    def _sync_clear_steam_appid(self, game_id: str):
        with self._game_mutation_lock:
            return self.app.library.merge(game_id, {'steam_appid': None})

    async def get_steam_shortcut_payload(self, game_id: str): return await _t(self._sync_get_steam_shortcut_payload, game_id)

    async def set_steam_appid(self, game_id: str, app_id: int): return await _t(self._sync_set_steam_appid, game_id, app_id)

    async def clear_steam_appid(self, game_id: str): return await _t(self._sync_clear_steam_appid, game_id)

    async def set_game_executable(self, game_id: str, executable: str): return await _t(self._sync_set_game_executable, game_id, executable)

    async def set_game_runner(self, game_id: str, runner: str): return await _t(self._sync_set_game_runner, game_id, runner)

    async def set_game_options(self, game_id: str, runner: str, compat_tool: str = ''): return await _t(self._sync_set_game_options, game_id, runner, compat_tool)

    async def add_local_game(self, title: str, executable: str): return await _t(self._sync_add_local_game, title, executable)

    def _update_game(self, game_id, patch):
        with self._game_mutation_lock:
            before = self.app.library.get(game_id) if 'compat_tool' in patch else None; r = self.app.library.update(game_id, patch)   # the game as it was: its launchers may follow its new Proton
            if r.get('ok'):
                self.app.restage(r['game']); from ..core.community_proton_follow import carry; carry(self.app, self._game_mutation_lock, before, r)
            return r

    def _sync_set_game_executable(self, game_id: str, executable: str):
        g = self.app.library.get(game_id)
        if not g:
            return {'ok': False, 'error': 'Not found'}
        from ..core.executable_choice import refusal; refused = refusal(g, executable)   # Or a real program of the game's own folder
        if refused: return refused
        return self._update_game(game_id, {'executable': executable})

    def _sync_set_game_runner(self, game_id: str, runner: str): return self._update_game(game_id, {'runner': runner})

    def _sync_set_game_options(self, game_id: str, runner: str, compat_tool: str = ''):
        patch = {'runner': runner}
        if compat_tool:
            patch['compat_tool'] = compat_tool
        return self._update_game(game_id, patch)

    def _sync_add_local_game(self, title: str, executable: str):
        with self._game_mutation_lock:
            if not is_file(executable):
                return {'ok': False, 'error': tr('Exécutable introuvable', 'Executable not found')}
            return self.app.library.add_local(title, executable)

    async def install_game(self, provider: str, game_id: str): return await self.app.install(provider, game_id)

    async def uninstall_game(self, game_id: str): return await self.app.uninstall_game(game_id)

    async def move_game(self, game_id: str, target_root: str): return await _t(self.app.move_game, game_id, target_root)

    async def launch_game(self, game_id: str):
        return await launch_library_game(self.app, game_id)

    async def get_launch_status(self, game_id: str):
        if self.app is None:
            return {'ok': False, 'state': 'never-launched', 'error': self._backend_unavailable()['error']}
        from ..core.shortcut_launch_status import launch_status;return launch_status(self.app, game_id)
