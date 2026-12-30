"""Private X display inside the existing silent-installer IPC/network sandbox."""
import os
from pathlib import Path
import select
import signal
import struct
import subprocess
import sys
import tempfile

def display_command(command, home, executable='',runtime=None):
    from .runners import find_executable
    from .i18n import tr   # not at the top: this file also runs as a script, before its package is set
    xvfb = runtime['path'] if runtime else find_executable('Xvfb', home)
    python = runtime['python'] if runtime else find_executable('python3', home)
    if not xvfb or not python:
        raise RuntimeError(tr('Xvfb et Python 3 requis pour l’affichage privé de l’installeur ; voir Paramètres › Avancé › Outils de compatibilité (paquet xorg-server-xvfb / xvfb).', 'Xvfb and Python 3 are needed for the installer’s private display; see Settings › Advanced › Compatibility tools (package xorg-server-xvfb / xvfb).'))
    from .inno_components import component_policy
    policy = component_policy(executable) if executable else None
    gate = ['--reviewed-setup', str(executable)] if policy and (policy.get('private_startup_gate') == 'dodi-up-v1' or policy.get('ignore_optional_web_links') is True) else []
    return [str(python), str(Path(__file__).resolve()), '--run', str(xvfb), *gate, '--', *map(str, command)]

def _authority(path, cookie, display=b''):
    # FamilyWild cookie: server reads it before a display number is allocated.
    fields = (b'', display, b'MIT-MAGIC-COOKIE-1', cookie)
    path.write_bytes(struct.pack('!H', 65535) + b''.join(struct.pack('!H', len(x)) + x for x in fields))
    path.chmod(0o600)

def _terminate(proc):
    if proc is None or proc.poll() is not None:return
    proc.terminate()
    try:proc.wait(timeout=.5)
    except subprocess.TimeoutExpired:
        proc.kill();proc.wait(timeout=.5)


def run_display(xvfb, command, ready_timeout=8, reviewed_setup=''):
    server = child = None
    read_fd, write_fd = os.pipe()
    handlers = {}
    def stopped(signum, _frame):
        raise SystemExit(128 + signum)
    try:
        for sig in (signal.SIGTERM, signal.SIGINT):
            handlers[sig] = signal.signal(sig, stopped)
        with tempfile.TemporaryDirectory(prefix='gamedeck-installer-display-') as tmp:
            try:
                auth = Path(tmp) / 'Xauthority'
                cookie = os.urandom(16)
                _authority(auth, cookie)
                server_env=dict(os.environ,GAMEDECK_XVFB_CACHE=str(Path(tmp)/'mesa-cache'))
                server = subprocess.Popen([str(xvfb), '-displayfd', str(write_fd), '-auth', str(auth),
                    '-nolisten', 'tcp', '-noreset', '-screen', '0', '1280x720x24'],
                    pass_fds=(write_fd,), env=server_env, stdin=subprocess.DEVNULL, close_fds=True)
                os.close(write_fd);write_fd = -1
                if not select.select([read_fd], [], [], ready_timeout)[0]:
                    raise RuntimeError('Délai de démarrage de l’affichage privé dépassé')
                number = os.read(read_fd, 32).strip()
                if not number.isdigit() or len(number) > 5 or server.poll() is not None:
                    raise RuntimeError('Affichage privé indisponible')
                _authority(auth, cookie, number)
                from .xvfb_runtime import child_environment
                env = dict(child_environment(os.environ), DISPLAY=':' + number.decode('ascii'), XAUTHORITY=str(auth))
                from .installer_uri_guard import installation_environment
                env = installation_environment(env, tmp, reviewed_setup)
                child = subprocess.Popen(list(command), env=env, stdin=subprocess.DEVNULL, close_fds=True)
                gate = watch = None
                try:
                    if reviewed_setup:
                        # Standalone system-Python helper: re-check the actual setup;
                        # neither remote hints nor a persisted job can enable input.
                        try:
                            from .inno_components import component_policy
                            policy = component_policy(reviewed_setup)
                            if policy and policy.get('private_startup_gate') == 'dodi-up-v1':
                                from .inno_private_gate import PrivateGate
                                gate = PrivateGate(env['DISPLAY'], cookie, reviewed_setup, server)
                        except Exception as exc:
                            print('Déverrouillage privé indisponible : ' + str(exc), file=sys.stderr)
                    try:   # An installer's error window ends the installation, said by its title
                        from .private_error_dialog import ErrorWatch, LINE, EXIT;watch = ErrorWatch(env['DISPLAY'], cookie, server)
                    except Exception:watch = None
                    while child.poll() is None:
                        title = watch.error() if watch else ''
                        if title:print(LINE.format(title=title), file=sys.stderr, flush=True);_terminate(child);return EXIT
                        if gate:
                            try:gate.tick()
                            except Exception as exc:
                                print('Déverrouillage privé indisponible : ' + str(exc), file=sys.stderr)
                                gate.close();gate=None
                        try:return child.wait(timeout=.25)
                        except subprocess.TimeoutExpired:pass
                    return child.returncode
                finally:
                    if gate:gate.close()
                    if watch:watch.close()
            finally:
                try:_terminate(child)
                finally:_terminate(server)
    finally:
        os.close(read_fd)
        if write_fd >= 0:os.close(write_fd)
        for sig, handler in handlers.items():signal.signal(sig, handler)


if __name__ == '__main__':
    # The helper runs under system Python inside bwrap. Use normal package imports
    # from this trusted plugin root so reachability checks cover its dependencies.
    if not __package__:
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]));__package__='gamedeck.core'
    args=sys.argv[3:];reviewed_setup=''
    if len(args)>=3 and args[0]=='--reviewed-setup':
        reviewed_setup=args[1];args=args[2:]
    if len(sys.argv) < 5 or sys.argv[1] != '--run' or not args or args[0] != '--':
        raise SystemExit('Usage: installer_display.py --run XVFB -- COMMAND ...')
    try:code = run_display(sys.argv[2], args[1:], reviewed_setup=reviewed_setup)
    except Exception as exc:
        print('Affichage privé : ' + str(exc), file=sys.stderr);code = 70
    raise SystemExit(code if code >= 0 else 128 - code)
