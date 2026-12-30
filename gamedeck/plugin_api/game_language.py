"""Language of a GameDeck-installed game: one recognised settings value, by game id only."""
from .common import to_thread as _t
from ..core.i18n import tr


class GameLanguageRpcMixin:
    def _game_language(self, game_id, language=None):
        from ..core import game_language
        from ..core.redaction import redact_text
        app = self.app
        if app is None: return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        game = app.library.get(game_id) if isinstance(game_id, str) and game_id else None
        if not game: return {'ok': False, 'error': tr('Jeu introuvable', 'Game not found')}
        try:
            if language is None: return game_language.describe(game, app.user)
            from ..core.game_busy import busy_answer   # The case said, and a free folder is free
            busy = busy_answer(app, game, 'de changer sa langue')
            if busy: return busy
            with self._game_mutation_lock:
                result = game_language.apply(game, language, app.user)
                if result.get('method') == 'unreal':   # Kept in the entry, written into the launcher
                    app.library.add(game)
                    if app.steam: app.steam.stage(game)
            try:
                # A launcher that is shown one language of this game (Plutonium · Black Ops) follows the change.
                from ..core.community_access import service_for
                result['launcher_updated'] = service_for(app, self._game_mutation_lock).plutonium.refresh_language(game_id)
            except (ValueError, OSError, RuntimeError, TypeError, KeyError, AttributeError):
                result['launcher_updated'] = None  # Said in the reply: the launcher keeps the previous language until its shortcut is checked.
            return result
        except ValueError as exc: return {'ok': False, 'error': redact_text(exc)}
        except OSError: return {'ok': False, 'error': tr('Réglage de langue non modifiable : fichier protégé ou disque indisponible', 'Language setting cannot be changed: protected file or drive unavailable')}

    async def get_game_language(self, game_id: str): return await _t(self._game_language, game_id)

    async def set_game_language(self, game_id: str, language: str): return await _t(self._game_language, game_id, language if isinstance(language, str) else '')

    async def set_ui_language(self, language: str):
        """The interface gives the language of Steam; the backend's messages follow it."""
        from ..core.i18n import set_language
        return {'ok': True, 'language': set_language(language if isinstance(language, str) else '')}
