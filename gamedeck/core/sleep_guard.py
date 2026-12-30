"""The console does not fall asleep while GameDeck moves a game's data.

Steam's Game Mode puts the console to sleep after a while without input, and the power menu's Sleep does it at once.
A download of 50 GB, an extraction or a move between disks was cut in the middle: the resume after waking exists, but a
sleep that does not come back loses the work and needs the power cut. While data
really moves — a download, a verification, an extraction, an installation, a move — GameDeck holds a logind inhibitor
(``systemd-inhibit --what=sleep:idle --mode=block``), and lets it go as soon as nothing moves. A queued, paused or
failed transfer holds nothing, nor does one that has received nothing for five minutes: a torrent without a source, a
torrent waiting in qBittorrent's own queue, a download waiting for the network kept a handheld awake without end. The inhibitor's command watches GameDeck's process: if GameDeck stops, the lock goes
with it. Where ``systemd-inhibit`` is missing, nothing is held and nothing breaks.
"""
import os
import shutil
import signal
import subprocess
import time

WHO = 'GameDeck'
WHY = 'Téléchargement, installation ou déplacement de jeu en cours'
_MOVING_TORRENT = frozenset({'downloading', 'verifying', 'installing', 'extracting'})
_MOVING_DIRECT = frozenset({'downloading', 'verifying', 'installing', 'extracting'})
SILENT_S = 300         # a « downloading » transfer that received nothing for that long lets the console sleep
_ASKING = frozenset({'metaDL', 'forcedMetaDL', 'stalledDL', 'queuedDL'})   # qBittorrent, before or between bytes
_CHECKING = frozenset({'checkingDL', 'checkingResumeData', 'allocating', 'moving'})
RETRY_S = 600          # a lock the system refused (polkit, no logind) is asked again ten minutes later, not every tick
CONFIRM_S = 0.5


def _number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def receiving(row, now=None):
    """False for a row that says « downloading » and receives nothing: no speed, and nothing new for SILENT_S."""
    if str(row.get('status') or '') != 'downloading':
        return True
    state = str(row.get('state') or '')
    if state in _CHECKING:
        return True
    if row.get('type') == 'torrent' and _number(row.get('dlspeed')) > 0 and state not in _ASKING:
        return True   # its progress is rounded to a thousandth: the speed says it first (0 when qBittorrent is silent)
    since = _number(row.get('last_progress_at')) or (_number(row.get('created_at')) if row.get('type') in ('http', 'torrent', 'direct') else 0)
    return not since or (time.time() if now is None else now) - since < SILENT_S


def moving(app, transfers_seen_active=True):
    """True while data moves. ``transfers_seen_active``: the transfer feed already said something is under way (the
    lists are only read then, so an idle console asks nothing more)."""
    try:
        moves = getattr(getattr(app, 'move_manager', None), '_active_moves', None)
        if moves:
            return True
    except Exception:
        pass
    if not transfers_seen_active:
        return False
    try:
        if any(str(j.get('status') or '') in _MOVING_TORRENT and receiving(j) for j in (app.torrent_pipeline.list(False) or [])):
            return True
    except Exception:
        pass
    try:
        return any(str(d.get('status') or '') in _MOVING_DIRECT and receiving(d) for d in (app.downloads.list() or []))
    except Exception:
        return False


class SleepGuard:
    def __init__(self, logs=None, popen=subprocess.Popen, which=shutil.which, env=None, killpg=os.killpg, clock=time.monotonic):
        self.logs, self.popen, self.which, self.env, self.killpg, self.clock = logs, popen, which, env, killpg, clock
        self.proc, self.refused_at, self.refusals = None, None, 0

    @property
    def held(self):
        return self.proc is not None and self.proc.poll() is None

    def _note(self, text):
        try:
            if self.logs:
                self.logs.add('info', text)
        except Exception:
            pass

    def hold(self, wanted):
        """Takes the lock when ``wanted`` and it is not held, lets it go when not ``wanted``. Returns whether it is held."""
        if not wanted:
            self.release()
            return False
        if self.held:
            return True
        if self.refused_at is not None and self.clock() - self.refused_at < RETRY_S:
            return False
        tool = self.which('systemd-inhibit')
        if not tool:
            return False
        if self.env is None:
            from .process_env import host_env
            self.env = host_env()
        watch = 'while kill -0 "$1" 2>/dev/null; do sleep 15; done'
        try:
            self.proc = self.popen([tool, '--what=sleep:idle', f'--who={WHO}', f'--why={WHY}', '--mode=block',
                                    '/bin/sh', '-c', watch, 'gamedeck-sleep-guard', str(os.getpid())],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   env=self.env, start_new_session=True)
        except OSError:
            self.proc = None
            return False
        try:   # refused (polkit, no logind): systemd-inhibit ends at once
            self.proc.wait(timeout=CONFIRM_S)
        except subprocess.TimeoutExpired:
            self.refused_at = None
            self._note('veille retenue : transfert, installation ou déplacement en cours')
            return True
        self.proc, self.refused_at = None, self.clock()
        self.refusals += 1
        if self.refusals == 1:
            self._note('veille non retenue : le système refuse le verrou (nouvel essai dans dix minutes)')
        return False

    def release(self):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        try:   # the inhibitor and its watching shell share their own process group (start_new_session)
            if proc.poll() is None:
                self.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=5)
        except Exception:
            try:
                self.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        self._note('veille rendue : plus rien ne bouge')
