"""A private filesystem endpoint shared with Steam containers; never a TCP listener."""
import errno
import os
import socket
import stat
from pathlib import Path


class ModeEndpointError(ValueError):
    pass


class ModeEndpoint:
    DIRECTORY, NAME = 'gamedeck-mode-ipc', 'choice.sock'

    def __init__(self):
        self.directory = self.node = None
        self.listener = None

    @staticmethod
    def open_directory(runtime, uid, *, create=True):
        if os.geteuid() != uid:
            raise ModeEndpointError('user_endpoint_required')
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
        parent = os.open(runtime, flags)
        try:
            info = os.fstat(parent)
            if info.st_uid != uid or stat.S_IMODE(info.st_mode) & 0o077:
                raise ModeEndpointError('runtime_not_private')
            if create:
                try:
                    os.mkdir(ModeEndpoint.DIRECTORY, 0o700, dir_fd=parent)
                except FileExistsError:
                    pass
            directory = os.open(ModeEndpoint.DIRECTORY, flags, dir_fd=parent)
            try:
                info = os.fstat(directory)
                if info.st_uid != uid or stat.S_IMODE(info.st_mode) & 0o077:
                    raise ModeEndpointError('endpoint_not_private')
                return directory
            except BaseException:
                os.close(directory)
                raise
        finally:
            os.close(parent)

    @classmethod
    def create(cls, runtime, uid, gid):
        endpoint = cls()
        try:
            endpoint.directory = cls.open_directory(runtime, uid)
            # Both sides address the pinned directory through their own /proc/self/fd.
            # This also keeps sun_path short for long/custom home/runtime paths.
            path = f'/proc/self/fd/{endpoint.directory}/{cls.NAME}'
            try:
                old = os.stat(cls.NAME, dir_fd=endpoint.directory, follow_symlinks=False)
            except FileNotFoundError:
                old = None
            if old is not None:
                if not stat.S_ISSOCK(old.st_mode) or old.st_uid not in {uid, os.geteuid()}:
                    raise ModeEndpointError('foreign_endpoint')
                probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    probe.settimeout(.1)
                    probe.connect(path)
                except OSError as exc:
                    if exc.errno != errno.ECONNREFUSED:
                        raise ModeEndpointError('endpoint_in_use') from exc
                else:
                    raise ModeEndpointError('endpoint_in_use')
                finally:
                    probe.close()
                now = os.stat(cls.NAME, dir_fd=endpoint.directory, follow_symlinks=False)
                if (now.st_dev, now.st_ino, now.st_ctime_ns) != (old.st_dev, old.st_ino, old.st_ctime_ns):
                    raise ModeEndpointError('endpoint_changed')
                os.unlink(cls.NAME, dir_fd=endpoint.directory)
            endpoint.listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            endpoint.listener.bind(path)
            endpoint.node = os.open(cls.NAME, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=endpoint.directory)
            info = os.fstat(endpoint.node)
            if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid():
                raise ModeEndpointError('endpoint_changed')
            # Creation runs only as the Steam user, never the privileged backend.
            # O_PATH pins the captured inode throughout its permission change.
            node = f'/proc/self/fd/{endpoint.node}'
            os.chmod(node, 0o600)
            if os.fstat(endpoint.node).st_uid != uid:
                raise ModeEndpointError('endpoint_changed')
            return endpoint
        except BaseException:
            endpoint.close()
            raise

    def close(self):
        if self.listener is not None:
            self.listener.close()
            self.listener = None
        if self.node is not None:
            try:
                saved = os.fstat(self.node)
                now = os.stat(self.NAME, dir_fd=self.directory, follow_symlinks=False)
                if stat.S_ISSOCK(now.st_mode) and (now.st_dev, now.st_ino) == (saved.st_dev, saved.st_ino):
                    os.unlink(self.NAME, dir_fd=self.directory)
            except OSError:
                pass
            os.close(self.node)
            self.node = None
        if self.directory is not None:
            os.close(self.directory)
            self.directory = None
