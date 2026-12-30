"""Event-loop-owned bounded requests. Never starts a game or accepts an executable."""
import asyncio
import re
import secrets
import time
from .launch_mode_direct import DirectChoice
from .launch_modes import LaunchModeError, mode_options; from .launch_mode_words import mode_word


class ModeRequests:
    def __init__(self, load_game, *, clock=time.monotonic, timeout=45.0, capacity=4, offers=None):
        self.load_game, self.clock, self.offers = load_game, clock, offers  # offers(game_id): more than modes to show at launch
        self.timeout, self.capacity = timeout, capacity
        self.pending, self.closed, self.preparing = {}, False, set()
        self.workers, self.direct, self.played = set(), DirectChoice(clock), {}

    def _live(self, row):
        return self.pending.get(row['token']) is row and not row['future'].done() and not self.closed

    def _cancel(self, row, reason):
        if self.pending.get(row['token']) is row:
            self.pending.pop(row['token'])
        if not row['future'].done():
            row['future'].set_result({'cancelled': True, 'reason': reason})

    def expire(self):
        for row in list(self.pending.values()):
            if self.clock() >= row['expires']:
                self._cancel(row, 'timeout')

    def _available(self, game_id):
        self.expire()
        if self.closed:
            raise LaunchModeError('service_stopped')
        if len(self.pending) + len(self.preparing) >= self.capacity:
            raise LaunchModeError('launch_queue_full')
        if game_id in self.preparing or any(row['game_id'] == game_id for row in self.pending.values()):
            raise LaunchModeError('launch_already_pending')

    def _options(self, game_id):
        try:
            game = self.load_game(game_id)
        except Exception as exc:
            raise LaunchModeError('installation_unavailable') from exc
        if not isinstance(game, dict) or game.get('id') != game_id:
            raise LaunchModeError('installation_unavailable')
        title = game.get('title')
        return mode_options(game, game.get('launch_modes')), title[:200] if isinstance(title, str) and title else 'GameDeck'

    async def _inspect(self, game_id):
        if len(self.workers) >= self.capacity:
            raise LaunchModeError('mode_inspection_busy')
        task = asyncio.create_task(asyncio.to_thread(self._options, game_id))
        self.workers.add(task)
        def finished(worker):
            self.workers.discard(worker)
            if not worker.cancelled():
                worker.exception()  # Retrieve failures even if the requesting RPC went away.
        task.add_done_callback(finished)
        try:
            return await asyncio.wait_for(asyncio.shield(task), timeout=3.0)
        except asyncio.TimeoutError as exc:
            raise LaunchModeError('mode_inspection_timeout') from exc

    async def begin(self, game_id, revision, peer):
        if not isinstance(game_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,179}', game_id):
            raise LaunchModeError('invalid_game_id')
        self._available(game_id)
        self.preparing.add(game_id)
        try:
            options, title = await self._inspect(game_id)
        finally:
            self.preparing.discard(game_id)
        self._available(game_id)  # Another request/unload may have run during file inspection.
        if revision != options['revision']:
            raise LaunchModeError('stale_choice')
        if len(options['modes']) < 2:
            raise LaunchModeError('multiple_modes_unavailable')
        ask = self.offers is not None and self.direct.sole(options['modes']) is not None and await asyncio.to_thread(self.offers, game_id)
        direct = self.direct.take(game_id, options['modes'], sole=not ask)
        if direct is not None:
            self.played[game_id] = {'id': direct, 'at': int(time.time())}
            return {'direct': {'mode': direct, 'revision': revision}}
        self.played.pop(game_id, None); token = secrets.token_urlsafe(24)  # the question is asked again: the mode of the launch before is not this launch's
        row = {'token': token, 'game_id': game_id, 'revision': revision, 'title': title,
               'modes': [{**m, 'label': mode_word(m['label'])} for m in options['modes']], 'peer': peer, 'expires': self.clock() + self.timeout,
               'future': asyncio.get_running_loop().create_future()}
        self.pending[token] = row
        return row

    def public(self, row):
        return {key: row[key] for key in ('token', 'game_id', 'revision', 'title', 'modes')}

    def snapshot(self):
        self.expire()
        return [self.public(row) for row in self.pending.values() if self._live(row)]

    async def respond(self, token, game_id, revision, mode):
        self.expire()
        row = self.pending.get(token) if isinstance(token, str) else None
        if not row or not self._live(row) or game_id != row['game_id'] or revision != row['revision']:
            return {'ok': False, 'error': 'launch_request_expired'}
        if mode is None:
            self._cancel(row, 'user')
            return {'ok': True, 'cancelled': True}
        if not isinstance(mode, str) or not any(m['id'] == mode for m in row['modes']):
            return {'ok': False, 'error': 'unknown_mode'}
        if row.get('resolving'):
            return {'ok': False, 'error': 'choice_pending'}
        row['resolving'] = True
        try:
            options, _ = await self._inspect(game_id)
        except asyncio.CancelledError:
            if self._live(row):
                self._cancel(row, 'interrupted')
            raise
        except LaunchModeError as exc:
            if self._live(row):
                self._cancel(row, 'installation_changed')
            return {'ok': False, 'error': str(exc)}
        self.expire()
        if not self._live(row):
            return {'ok': False, 'error': 'launch_request_expired'}
        if options['revision'] != revision or not any(m['id'] == mode for m in options['modes']):
            self._cancel(row, 'installation_changed')
            return {'ok': False, 'error': 'modes_changed'}
        row['future'].set_result({'mode': mode, 'revision': revision})
        self.played[game_id] = {'id': mode, 'at': int(time.time())}  # Handed to the wrapper: asked for, not a session observed.
        self.pending.pop(row['token'])
        return {'ok': True}

    def disconnect(self, row, peer):
        if self._live(row) and row['peer'] == peer:
            self._cancel(row, 'disconnected')

    def stop(self):
        self.closed = True
        for row in list(self.pending.values()):
            self._cancel(row, 'unload')
