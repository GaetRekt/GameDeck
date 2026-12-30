"""Steam-user selector client. Prints a mode ID, never executes a game or command."""
import json
import os
from pathlib import Path
import socket
import stat
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, '') and str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from gamedeck.core.launch_mode_endpoint import ModeEndpoint
from gamedeck.core.launch_modes import LaunchModeError, mode_options, resolve_mode


def read_plan(path, revision):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_uid != os.geteuid() or not 0 < before.st_size <= 65536:
            raise LaunchModeError('invalid_user_plan')
        raw = stream.read(65537)
        after = os.fstat(stream.fileno())
        if (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise LaunchModeError('user_plan_changed')
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {'schema', 'game', 'plan'} or type(data['schema']) is not int or data['schema'] != 1:
        raise LaunchModeError('invalid_user_plan')
    options = mode_options(data['game'], data['plan'])
    if options['revision'] != revision or len(options['modes']) < 2:
        raise LaunchModeError('stale_choice')
    return data, options


def choose_mode(path, revision, runtime):
    data, options = read_plan(path, revision)
    directory = node = None
    try:
        directory = ModeEndpoint.open_directory(runtime, os.geteuid(), create=False)
        node = os.open(ModeEndpoint.NAME, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
        info = os.fstat(node)
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid():
            raise LaunchModeError('invalid_endpoint')
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(50)
            client.connect(f'/proc/self/fd/{node}')
            _, server_uid, _ = struct.unpack('3i', client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if server_uid not in {0, os.geteuid()}:
                raise LaunchModeError('invalid_endpoint')
            client.sendall((json.dumps({'schema': 1, 'game_id': options['game_id'], 'revision': revision})+'\n').encode())
            with client.makefile('rb') as stream:
                raw = stream.readline(2049)
        if not raw.endswith(b'\n') or len(raw) > 2048:
            raise LaunchModeError('invalid_mode_response')
        reply = json.loads(raw)
        if not isinstance(reply, dict):
            raise LaunchModeError('invalid_mode_response')
        if reply.get('cancelled') is True:
            return None
        selected = reply.get('mode')
        if reply.get('revision') != revision or not isinstance(selected, str) or selected not in {m['id'] for m in options['modes']}:
            raise LaunchModeError('mode_unavailable')
        resolve_mode(data['game'], data['plan'], selected, revision)  # Revalidate after the user waited.
        return selected
    finally:
        if node is not None:
            os.close(node)
        if directory is not None:
            os.close(directory)


def main():
    import argparse
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--plan', required=True)
    parser.add_argument('--revision', required=True)
    parser.add_argument('--runtime', default=f'/run/user/{os.geteuid()}')
    args = parser.parse_args()
    selected = choose_mode(args.plan, args.revision, args.runtime)
    if selected is None:
        return 130
    print(selected)
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception:
        print('GameDeck : choix du mode indisponible. Relancer le jeu une fois le plugin prêt.', file=sys.stderr)
        raise SystemExit(1)
