"""Pass user-created endpoint descriptors to Decky's privileged event loop."""
import os
import socket
import stat
import struct
from .launch_mode_endpoint import ModeEndpoint, ModeEndpointError

_MAGIC = b'GDMode1'


def _release_copies(endpoint):
    if endpoint.listener is not None:
        endpoint.listener.close()
        endpoint.listener = None
    for key in ('node', 'directory'):
        fd = getattr(endpoint, key)
        if fd is not None:
            os.close(fd)
            setattr(endpoint, key, None)


def send_endpoint(channel, endpoint):
    """Caller runs as Steam user. Only release copies after receiver acknowledges."""
    try:
        channel.settimeout(3)
        fds = [endpoint.listener.fileno(), endpoint.directory, endpoint.node]
        sent = channel.sendmsg([_MAGIC], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack('3i', *fds))])
        if sent != len(_MAGIC) or channel.recv(1) != b'A':
            raise ModeEndpointError('endpoint_transfer_rejected')
    except BaseException:
        endpoint.close()
        raise
    _release_copies(endpoint)


def receive_endpoint(channel, uid):
    """Validate every received fd; never chmod/chown user paths as root."""
    fds, listener = [], None
    try:
        channel.settimeout(3)
        data, control, flags, _ = channel.recvmsg(64, socket.CMSG_SPACE(12), socket.MSG_CMSG_CLOEXEC)
        for level, kind, payload in control:
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                usable = len(payload) - len(payload) % 4
                fds.extend(struct.unpack(f'{usable//4}i', payload[:usable]))
        if data != _MAGIC or flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC) or len(fds) != 3:
            raise ModeEndpointError('invalid_endpoint_transfer')
        listener = socket.socket(fileno=fds[0])
        if listener.family != socket.AF_UNIX or listener.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) != socket.SOCK_STREAM:
            raise ModeEndpointError('local_socket_required')
        server, directory, node = [os.fstat(fd) for fd in fds]
        if server.st_uid != uid or not stat.S_ISDIR(directory.st_mode) or directory.st_uid != uid or stat.S_IMODE(directory.st_mode) & 0o077:
            raise ModeEndpointError('endpoint_not_private')
        if not stat.S_ISSOCK(node.st_mode) or node.st_uid != uid or stat.S_IMODE(node.st_mode) != 0o600:
            raise ModeEndpointError('invalid_socket_node')
        current = os.stat(ModeEndpoint.NAME, dir_fd=fds[1], follow_symlinks=False)
        if not stat.S_ISSOCK(current.st_mode) or (current.st_dev, current.st_ino) != (node.st_dev, node.st_ino):
            raise ModeEndpointError('endpoint_changed')
        endpoint = ModeEndpoint()
        endpoint.listener, endpoint.directory, endpoint.node = listener, fds[1], fds[2]
        channel.sendall(b'A')
        return endpoint
    except BaseException:
        try:
            channel.sendall(b'N')
        except OSError:
            pass
        if listener is not None:
            listener.detach()
        for fd in fds:
            try:
                os.close(fd)
            except OSError:
                pass
        raise
