"""Create endpoint under user credentials, with no global euid/umask changes."""
import os
from pathlib import Path
import socket
import subprocess
from . import launch_mode_endpoint_helper
from .launch_mode_endpoint import ModeEndpointError
from .launch_mode_endpoint_transfer import receive_endpoint


def spawn_endpoint(runtime, uid, gid, python, home):
    if os.geteuid() not in {0, uid}:
        raise ModeEndpointError('user_endpoint_required')
    helper = Path(launch_mode_endpoint_helper.__file__)
    parent, child = socket.socketpair()
    proc, endpoint, transferred = None, None, False
    try:
        credentials = {'user': uid, 'group': gid, 'extra_groups': []} if os.geteuid() == 0 else {}
        proc = subprocess.Popen([str(python), '-I', str(helper), '--channel', str(child.fileno()), '--runtime', str(runtime)],
                                cwd=home, env={'PATH': os.defpath, 'HOME': str(home), 'XDG_RUNTIME_DIR': str(runtime)},
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                close_fds=True, pass_fds=(child.fileno(),), start_new_session=True, **credentials)
        child.close()
        endpoint = receive_endpoint(parent, uid)
        if proc.wait(timeout=1) != 0:
            raise ModeEndpointError('user_endpoint_helper_failed')
        transferred = True
        return endpoint
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ModeEndpointError('user_endpoint_helper_failed') from exc
    finally:
        parent.close();child.close()
        if not transferred and endpoint is not None:
            endpoint.close()
        if proc is not None and proc.poll() is None:
            # Only this retained child handle; never kill a Steam/game process.
            proc.terminate()
            try:
                proc.wait(timeout=.2)
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=.2)
                except subprocess.TimeoutExpired:
                    pass
