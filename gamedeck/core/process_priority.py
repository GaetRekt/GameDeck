"""Background work never competes with the running game.

Downloads (aria2c/curl) and extractions (7-Zip/unrar/YSI) used to run at normal CPU and I/O
priority — a multi-threaded 7z extraction during a game costs frames. Like Steam's own
download/shader work, they now run under ``nice -n 10`` and the ``idle`` I/O class when the
tools exist (util-linux/coreutils on SteamOS, Bazzite, CachyOS); otherwise the command is
returned unchanged (never a hard dependency).

``nice`` keeps the CPU's turn for the game, not its cache nor the memory it shares
with the GPU (its unified GDDR6): a 7-Zip on twelve threads during a game still costs frames. While a game runs
(``set_game_running``, from the play transitions of domains/control_operations), an extraction that starts takes four
threads (``-mmt4``, two; 7-Zip also opens RAR archives here, GameDeck runs no unrar of its own). One started before the game
keeps its threads: 7-Zip cannot change them while it runs.

A ZIP or a tar is unpacked by Python itself (zipfile, tarfile), inside the plugin's process: ``lowered`` runs that work
on a thread of its own at the same ``nice`` 10 and in the ``idle`` I/O class — only that thread, never Decky's process
nor the thread that waits for it, so the plugin's answers keep their priority. The thread ends with the work: nothing
has to be raised back, which an unprivileged process could not do.
"""
import ctypes
import os
import platform
import shutil
import threading

_CACHE = {}


def _tool(name):
    if name not in _CACHE:
        _CACHE[name] = shutil.which(name) or ''
    return _CACHE[name]


def background_command(cmd):
    """Prefix ``cmd`` with low CPU/I-O priority wrappers when available."""
    cmd = [str(x) for x in (cmd or [])]
    if not cmd or cmd[0] in {'nice', 'ionice'} or cmd[0].endswith(('/nice', '/ionice')):
        return cmd
    prefix = []
    nice = _tool('nice')
    if nice:
        prefix += [nice, '-n', '10']
    ionice = _tool('ionice')
    if ionice:
        prefix += [ionice, '-c', '3']
    return prefix + cmd


_GAME = {'running': False}
# Two threads, not four — measured on a console, 7-Zip on four took 3.4 to 3.6 cores of a game
GAME_THREADS = 2


def game_running():
    return _GAME['running']


def set_game_running(running):
    was, _GAME['running'] = _GAME['running'], bool(running)
    if was != _GAME['running']:
        # The installation units already running are held (disk, memory, cores) or lifted at once
        from .install_scope import set_game_mode
        set_game_mode(_GAME['running'])


def archive_threads():
    """7-Zip's switch for the number of threads: two while a game runs, none (all of them) otherwise."""
    return [f'-mmt{GAME_THREADS}'] if _GAME['running'] else []


BACKGROUND_NICE = 10
_IOPRIO_CLASS_IDLE = 3
_IOPRIO_WHO_PROCESS = 1                      # a thread's id names that thread alone
_IOPRIO_SYSCALLS = {'x86_64': (251, 252), 'aarch64': (30, 31)}   # ioprio_set, ioprio_get


def _ioprio(call, *args):
    numbers = _IOPRIO_SYSCALLS.get(platform.machine())
    if not numbers:
        return -1
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        return int(libc.syscall(numbers[0 if call == 'set' else 1], *[ctypes.c_long(a) for a in args]))
    except Exception:
        return -1


def thread_io_class(tid=None):
    """The I/O class of a thread (0 none, 1 real time, 2 best effort, 3 idle); -1 when it cannot be read."""
    value = _ioprio('get', _IOPRIO_WHO_PROCESS, int(tid or threading.get_native_id()))
    return value >> 13 if value >= 0 else -1


def lower_this_thread():
    """The calling thread, and it alone, at nice 10 and in the idle I/O class; each step skipped when refused."""
    tid = threading.get_native_id()
    try:
        if os.getpriority(os.PRIO_PROCESS, tid) < BACKGROUND_NICE:
            os.setpriority(os.PRIO_PROCESS, tid, BACKGROUND_NICE)
    except (OSError, AttributeError):
        pass
    _ioprio('set', _IOPRIO_WHO_PROCESS, tid, _IOPRIO_CLASS_IDLE << 13)


def lowered(work, *args, **kwargs):
    """``work(*args, **kwargs)`` on a thread of its own, lowered (lower_this_thread); its answer or its error given back."""
    out = {}

    def run():
        lower_this_thread()
        try:
            out['value'] = work(*args, **kwargs)
        except BaseException as exc:          # given back to the caller as it was raised
            out['error'] = exc

    worker = threading.Thread(target=run, name='gamedeck-unpack', daemon=True)
    worker.start()
    worker.join()
    if 'error' in out:
        raise out['error']
    return out.get('value')
