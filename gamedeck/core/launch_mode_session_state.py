"""A mode picker cancelled before game execution is not a crash or play session."""
from collections import OrderedDict
import threading
import time


class ModeSessionState:
    def __init__(self, load_game, lookup_app, *, clock=time.monotonic):
        self.load_game, self.lookup_app, self.clock = load_game, lookup_app, clock
        self.lock = threading.Lock()
        self.links, self.states = OrderedDict(), OrderedDict()

    def game(self, game_id):
        game = self.load_game(game_id)
        if isinstance(game, dict) and game.get('id') == game_id:
            with self.lock:
                self.links.pop(game_id, None)
                self.links[game_id] = {'catalog_id': str(game.get('catalog_id') or ''), 'steam_appid': game.get('steam_appid')}
                while len(self.links) > 64:self.links.popitem(last=False)
        return game

    def _set(self, game_id, token, status):
        with self.lock:
            current = self.states.get(game_id)
            if status != 'pending' and (current is None or current['token'] != token):
                return
            self.states.pop(game_id, None)
            if status != 'accepted':
                self.states[game_id] = {'token': token, 'status': status, 'at': self.clock(), **self.links.get(game_id, {'catalog_id': ''})}
            while len(self.states) > 64:self.states.popitem(last=False)

    def requested(self, game_id, token):
        self._set(game_id, token, 'pending')

    def selected(self, game_id, token, mode):
        self._set(game_id, token, 'cancelled' if mode is None else 'accepted')

    def closed(self, game_id, token, outcome):
        if isinstance(outcome, dict) and outcome.get('cancelled') is True:
            self._set(game_id, token, 'cancelled')

    def cancelled_for_app(self, app_id):
        now = self.clock()
        with self.lock:
            active = {gid: row for gid, row in self.states.items() if 0 <= now-row['at'] <= 60}
        if not active:
            return False  # No catalogue lookup at all on ordinary game stop.
        entry = self.lookup_app(app_id)
        if isinstance(entry, dict):
            gid = entry.get('installed_game_id');row = active.get(gid)
            if not row or not row['catalog_id'] or row['catalog_id'] != entry.get('id'):return False
        else:
            candidates = [(gid, row) for gid, row in active.items() if not row['catalog_id'] and row.get('steam_appid') == app_id]
            if len(candidates) != 1:return False
            gid, row = candidates[0];game = self.load_game(gid)
            if not isinstance(game, dict) or game.get('id') != gid or game.get('catalog_id') or game.get('steam_appid') != app_id:return False
        with self.lock:
            if self.states.get(gid) is not row:return False
            self.states.pop(gid, None)
        return True

    def counts(self):
        with self.lock:
            return {'pending': sum(r['status']=='pending' for r in self.states.values()),
                    'cancelled': sum(r['status']=='cancelled' for r in self.states.values())}
