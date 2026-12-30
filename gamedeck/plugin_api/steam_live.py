"""The Steam game of catalogue rows as Steam's store tells it today (core/steam_live_number): the same number, name and genres
for the Catalogue's sheet, its tiles and the merged store."""
from .common import to_thread as _t


def _answer(app, pairs, language, cc):
    from ..core.steam_live_number import keep_in, live_numbers; from ..core.steam_live_releases import releases
    if app is not None and getattr(app, 'settings', None) is not None and app.settings.get().get('catalog_store_enrichment') is False:
        return {'ok': False, 'items': {}}   # the store's facts are off in the settings
    if getattr(app, 'settings_dir', None):
        keep_in(app.settings_dir / 'steam-live-numbers.json')
    try:
        named, dated = releases(app)
        return {'ok': True, 'items': live_numbers(pairs or [], language, cc, named=named, dated=dated)}
    except Exception:  # noqa: BLE001 — never an error for the page
        return {'ok': False, 'items': {}}


def _prices(app, appids, cc):
    from ..core.steam_store_prices import prices
    if app is not None and getattr(app, 'settings', None) is not None and app.settings.get().get('catalog_store_enrichment') is False:
        return {'ok': False, 'items': {}}
    return {'ok': True, 'items': prices(appids or [], cc)}


class SteamLiveRpcMixin:
    async def steam_live_numbers(self, pairs: list = (), language: str = 'english', cc: str = ''): return await _t(_answer, self.app, pairs, language, cc)
    async def steam_store_prices(self, appids: list = (), cc: str = ''): return await _t(_prices, self.app, appids, cc)
