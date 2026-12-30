"""What a game's page asks for: Steam's games by their name, what linking one does, and the game's last session."""
from .common import to_thread as _t
from ..core.i18n import tr


def _down():
    return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}


def _candidates(app, catalog_id, query):
    from ..core.store_link_choice import candidates
    entry = app.catalog.get(catalog_id)
    if not entry:return {'ok': False, 'error': 'Catalog entry not found', 'items': []}
    if app.settings.get().get('catalog_store_enrichment') is False:
        return {'ok': False, 'items': [], 'error': tr('Enrichissement Store désactivé dans les paramètres du catalogue', 'Store enrichment disabled in the catalogue settings')}
    return candidates(app.store_metadata, entry, query)


def _preview(app, catalog_id, app_id):
    from ..core.store_link_choice import preview
    return preview(app.catalog, catalog_id, app_id)


def _last(app, catalog_id):
    from ..core.last_session import last_session
    return {'ok': True, 'session': last_session(app, catalog_id)}


def _program(app, catalog_id, use):
    from ..core import program_moved   # Its program is gone: the new one, found then used
    return (program_moved.use_moved_program if use else program_moved.moved_program)(app, catalog_id)


class GamePageRpcMixin:
    async def catalog_store_candidates(self, catalog_id: str, query: str = ''): return await _t(_candidates, self.app, catalog_id, query) if self.app is not None else _down()
    async def catalog_store_link_preview(self, catalog_id: str, app_id: int): return await _t(_preview, self.app, catalog_id, app_id) if self.app is not None else _down()
    async def get_last_session(self, catalog_id: str): return await _t(_last, self.app, catalog_id) if self.app is not None else _down()
    async def get_moved_program_for_catalog(self, catalog_id: str): return await _t(_program, self.app, catalog_id, False) if self.app is not None else _down()
    async def use_moved_program_for_catalog(self, catalog_id: str): return await _t(_program, self.app, catalog_id, True) if self.app is not None else _down()
