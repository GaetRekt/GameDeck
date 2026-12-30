"""Bounded Unix transport for one explicit mode choice, without process execution."""
import asyncio
import json
import inspect
import os
import socket
import struct
from .launch_modes import LaunchModeError


class ModeSocketServer:
    def __init__(self, requests, emit, uid, *, max_clients=8):
        self.requests, self.emit, self.uid = requests, emit, uid
        self.max_clients = max_clients
        self.server, self.stopping, self.tasks, self.writers = None, False, set(), set()

    async def start(self, listener):
        if listener.family != socket.AF_UNIX:
            raise ValueError('local_socket_required')
        options = {}
        if 'cleanup_socket' in inspect.signature(asyncio.get_running_loop().create_unix_server).parameters:
            options['cleanup_socket'] = False  # Endpoint owns its pinned inode, not getsockname's sender fd path.
        self.server = await asyncio.start_unix_server(self._accepted, sock=listener, limit=4096, backlog=8, **options)

    def _accepted(self, reader, writer):
        if self.stopping or len(self.tasks) >= self.max_clients:
            writer.close()
            return
        self.writers.add(writer)
        task = asyncio.create_task(self._serve(reader, writer))
        self.tasks.add(task)
        def finished(done):
            self.tasks.discard(done)
            if not done.cancelled():
                done.exception()
        task.add_done_callback(finished)

    @staticmethod
    async def _send(writer, value):
        writer.write(json.dumps(value, separators=(',', ':')).encode() + b'\n')
        await asyncio.wait_for(writer.drain(), 1.0)

    async def _emit(self, name, payload):
        if not callable(self.emit):
            raise LaunchModeError('frontend_unavailable')
        await asyncio.wait_for(self.emit(name, payload), 2.0)

    async def _answer(self, writer, game_id, reply):
        """Answer the wrapper; when it gets a mode, say so to the frontend (social presence) — never a reason to fail."""
        await self._send(writer, reply)
        try:
            if reply.get('mode'): await self._emit('gamedeck_launch_mode_started', {'game_id': game_id, 'mode': reply['mode']})
        except Exception:
            pass

    async def _serve(self, reader, writer):
        row, disconnected = None, None
        peer = None
        try:
            raw = writer.get_extra_info('socket').getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
            pid, uid, gid = struct.unpack('3i', raw)
            if uid != self.uid:
                raise LaunchModeError('caller_not_allowed')
            peer = (pid, uid, gid)
            frame = await asyncio.wait_for(reader.readline(), 5.0)
            if not frame.endswith(b'\n') or len(frame) > 2048:
                raise LaunchModeError('invalid_request')
            data = json.loads(frame)
            if not isinstance(data, dict) or set(data) != {'schema', 'game_id', 'revision'} or type(data['schema']) is not int or data['schema'] != 1:
                raise LaunchModeError('invalid_request')
            row = await self.requests.begin(data['game_id'], data['revision'], peer)
            if 'direct' in row:  # Nothing to choose: answer the wrapper without opening a dialog.
                reply, row = row['direct'], None
                await self._answer(writer, data['game_id'], reply)
                return
            await self._emit('gamedeck_launch_mode_requested', self.requests.public(row))
            disconnected = asyncio.create_task(reader.read(1))
            remaining = max(0.0, row['expires'] - self.requests.clock())
            done, _ = await asyncio.wait([row['future'], disconnected], timeout=remaining, return_when=asyncio.FIRST_COMPLETED)
            if disconnected in done:
                self.requests.disconnect(row, peer)
                return
            if row['future'] not in done:
                self.requests.expire()
                raise LaunchModeError('launch_request_expired')
            await self._answer(writer, row['game_id'], await row['future'])
        except asyncio.CancelledError:
            raise
        except (LaunchModeError, ValueError, UnicodeError, asyncio.TimeoutError) as exc:
            code = str(exc) if isinstance(exc, LaunchModeError) else 'invalid_request'
            try:
                await self._send(writer, {'error': code})
            except (OSError, asyncio.TimeoutError):
                pass
        except Exception:
            try:
                await self._send(writer, {'error': 'mode_request_failed'})
            except (OSError, asyncio.TimeoutError):
                pass
        finally:
            if disconnected is not None:
                disconnected.cancel()
                await asyncio.gather(disconnected, return_exceptions=True)
            if row is not None:
                self.requests.disconnect(row, peer)
                if not self.stopping:
                    try:
                        await self._emit('gamedeck_launch_mode_closed', {'token': row['token']})
                    except (Exception, asyncio.CancelledError):
                        pass
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), .1)
            except (Exception, asyncio.CancelledError):
                writer.transport.abort()
            self.writers.discard(writer)

    async def stop(self):
        self.stopping = True
        self.requests.stop()
        if self.server is not None:
            self.server.close()
        if self.tasks:
            _, pending = await asyncio.wait(self.tasks, timeout=.3)
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.wait(pending, timeout=.2)
        for writer in list(self.writers):
            writer.transport.abort()
        if self.server is not None:
            try:
                await asyncio.wait_for(self.server.wait_closed(), .2)
            except asyncio.TimeoutError:
                pass
