"""The keyboard layout GameDeck derives from Steam's own template for the games that read only arrows and Z/X/C."""
from .common import to_thread as _t
from ..core.i18n import tr


class KeyboardLayoutRpcMixin:
    def _keyboard_layout(self, family):
        from ..core import keyboard_layout
        app = self.app
        if app is None: return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        try:
            return keyboard_layout.ensure(app.home, family, app.user)
        except (OSError, ValueError):
            return {'ok': False, 'error': tr('Disposition manette indisponible', 'Controller layout unavailable')}

    async def ensure_keyboard_layout(self, family: str): return await _t(self._keyboard_layout, family)
