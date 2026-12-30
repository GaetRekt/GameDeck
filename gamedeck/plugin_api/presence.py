"""Social presence of a GameDeck game, read by GameDeck's own frontend when Steam starts or stops an app."""
from gamedeck import __version__ as BACKEND_VERSION
from .common import to_thread as _t
from ..core.i18n import tr


class PresenceRpcMixin:
    async def get_presence_activities(self, app_ids: list):
        from ..core.presence_activity import first_activity
        if self.app is None: return {'ok': False, 'known': False, 'version': BACKEND_VERSION}
        try: found = await _t(first_activity, self.app, lambda appid: self._community_call('context', appid), app_ids)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return {'ok': False, 'known': False, 'version': BACKEND_VERSION}
        return {'ok': True, 'version': BACKEND_VERSION, **found}

    async def get_community_launcher_offers(self, game_id: str):
        """The launchers an installed game could be associated with (see core.community_plays.offers)."""
        return await _t(self._community_call, 'offers', game_id)

    async def get_windows_components_working(self):
        """Whether a game's bundled Windows components are being installed right now (see core.windows_deps_working)."""
        from ..core.windows_deps_working import said
        if self.app is None: return {'ok': False, 'working': False}
        try: return {'ok': True, **await _t(said, self.app)}
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return {'ok': False, 'working': False}

    async def note_steam_name(self, shown: str, account_id: int = 0):
        """The name Steam shows, told by the interface when it loads: the player's name in games is drawn from it when
        none was chosen in the settings (see domains.player_names). Answers the name in use."""
        from ..domains.player_names import apply
        if self.app is None or not isinstance(shown, str) or type(account_id) is not int: return {'ok': False, 'name': '', 'explicit': False}
        return await _t(apply, self.app, shown[:64], account_id)

    async def get_borrowed_identity(self, app_id: int):
        """The Steam AppID one of GameDeck's games is launched under when it is not its own (see core.borrowed_identity)."""
        from ..core.borrowed_identity import borrowed_identity
        if self.app is None: return {'ok': False, 'known': False}
        try: found = await _t(borrowed_identity, self.app, app_id)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return {'ok': False, 'known': False}
        return {'ok': True, **found}

    async def find_lobby_game(self, borrowed_appid: int, store_appid: int = 0, title: str = ''):
        """This console's own copy of a game a friend plays in a Steam lobby (see core.lobby_identity)."""
        from ..core.lobby_identity import find_lobby_game
        if self.app is None: return {'ok': False, 'known': False}
        try: found = await _t(find_lobby_game, self.app, borrowed_appid, store_appid, title)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return {'ok': False, 'known': False}
        return {'ok': True, **found}

    async def note_lobby_join(self, borrowed_appid: int, ok: bool, reason: str = '', handed: int = 0):
        """The outcome of a lobby join, written to the log (see core.lobby_join_note)."""
        from ..core.lobby_join_note import join_note
        from ..core.redaction import redact_text
        if self.app is None: return {'ok': False}
        try: await _t(self.app.logs.add, 'info' if ok is True else 'warning', redact_text(join_note(borrowed_appid, ok, reason, handed)))
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return {'ok': False}
        return {'ok': True}

    async def get_lan_party(self, app_id: int, started_at: float = 0):
        """Whether one of GameDeck's games hosts a party right now: on the local network (core.lan_party), or in a
        room opened by its code (core.room_code). One call for both; `capable` when either may ever be.
        `started_at`: when the interface saw this launch begin (milliseconds), 0 when it did not see it."""
        from ..core.lan_party import hosted
        from ..core.room_code import hosted as hosted_room
        down = {'ok': False, 'capable': False, 'lanInfo': None, 'roomInfo': None}
        if self.app is None: return down
        since = started_at / 1000 if type(started_at) in (int, float) and 0 < started_at < 1e14 else 0
        try: lan, room = await _t(hosted, self.app, app_id), await _t(hosted_room, self.app, app_id, since)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return down
        return {'ok': True, 'capable': bool(lan['capable'] or room['capable']), 'lanInfo': lan['lanInfo'], 'roomInfo': room['roomInfo']}

    async def prepare_room_join(self, room: dict):
        """This console's own copy of the game a friend opened a room in, and where to type the code."""
        from ..core.room_code import prepare
        if self.app is None: return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        try: return await _t(prepare, self.app, room)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return {'ok': False, 'error': tr('Préparation impossible ; rien n’a été lancé.', 'Preparation failed; nothing was started.')}

    async def find_lan_game(self, lan: dict):
        """This console's own copy of the game a friend hosts on the local network; nothing is written."""
        from ..core.lan_party import find, read
        if self.app is None: return {'ok': False, 'known': False}
        told = read(lan)
        if told is None: return {'ok': True, 'known': False, 'invalid': True}
        try: copy = await _t(find, self.app, told[2], lan.get('game') if isinstance(lan.get('game'), str) else '')
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return {'ok': False, 'known': False}
        return {'ok': True, 'known': False} if copy is None else {'ok': True, 'known': True, 'app_id': copy[1], 'title': str(copy[0].get('title') or '')[:120]}

    async def prepare_lan_join(self, lan: dict):
        """The friend's address written where the game keeps it, before the interface starts the game."""
        from ..core.lan_party import prepare
        if self.app is None: return {'ok': False, 'error': tr('Le Catalogue ne répond pas encore', 'The Catalog is not answering yet')}
        try: return await _t(prepare, self.app, lan)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError): return {'ok': False, 'error': tr('Préparation impossible ; rien n’a été lancé.', 'Preparation failed; nothing was started.')}
