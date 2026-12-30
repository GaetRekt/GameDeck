"""A heavy installation runs in its own systemd unit, never in Decky's.

A FitGirl repack's unpacker (cls-magic2_x64, 4.7 GiB) ran in the cgroup of
``plugin_loader.service``, GameDeck's backend being a child of Decky's loader. The kernel ran out of memory and killed
it; systemd's ``OOMPolicy=stop`` then stopped the whole service: Decky and every plugin, the console refusing
connections for a minute, the installation started again from its beginning.

A Windows setup (``run_installer``) and a 7-Zip extraction now start as a transient scope of the system manager
(``systemd-run --scope``, the backend being root): their own cgroup, outside Decky's, with ``MemoryHigh``/``MemoryMax``
taken from the machine's memory and ``OOMPolicy=kill`` (one killed process takes the whole installation with it, never
half a setup left waiting on an error box). ``choom`` makes the installation the kernel's first choice when memory
runs out, before the game or Steam. A lack of memory then stops the installation only; the caller is told
(:meth:`Scope.verdict`) and the job takes it from there (``install_memory.memory_stopped``).

Without systemd (``systemd-run`` absent, no ``/run/systemd/system``), for a backend that is not root, or when a first
trial scope is refused, the command is returned as before: never a new dependency. The units are named
``gamedeck-install-…``; the ones still running are stopped when GameDeck unloads, and the ones a previous run left are
stopped when it starts (an installation GameDeck no longer follows must not keep writing in the game's folder).
"""
from __future__ import annotations

import os
import pwd
import re
import shutil
import subprocess
import threading
import uuid

PREFIX = 'gamedeck-install-'
SYSTEMD_DIR = '/run/systemd/system'
SLICE = '/sys/fs/cgroup/system.slice'
OOM_SCORE = 500
GIB = 1024 ** 3
_LOCK = threading.Lock()
_LIVE: dict[str, 'Scope'] = {}
_PLANS: dict[tuple, tuple | None] = {}
_UNIT_CHARS = re.compile(r'[^A-Za-z0-9_.:-]+')
# A trial run of the lack of memory — the ceiling of ONE job's units, lowered for its first try
# only (set by an install marked ``trial``, gone at the first stop for lack of memory, so the automatic new try runs with the
# machine's limits). Never above what ``limits`` gives, never under TRIAL_FLOOR; nothing persisted.
TRIAL_FLOOR = 64 * 1024 ** 2
_TRIAL_CEILINGS: dict[str, int] = {}


def set_trial_ceiling(job, ceiling):
    """Lowers the MemoryMax of the units of ``job`` to ``ceiling`` bytes until ``clear_trial_ceiling``; the value kept."""
    try:
        value = max(TRIAL_FLOOR, int(ceiling))
    except (TypeError, ValueError, OverflowError):
        return 0
    with _LOCK:
        _TRIAL_CEILINGS[str(job)] = value
    return value


def clear_trial_ceiling(job):
    with _LOCK:
        return _TRIAL_CEILINGS.pop(str(job), None)


def trial_ceiling(job):
    with _LOCK:
        return _TRIAL_CEILINGS.get(str(job))


def _euid():
    """0 only for the real root: in a user namespace (« unshare -r », some sandboxes) uid 0 maps to a plain user, who
    cannot ask the system manager for a unit."""
    uid = os.geteuid()
    if uid != 0:
        return uid
    try:
        with open('/proc/self/uid_map', encoding='ascii') as handle:
            first = handle.readline().split()
        if len(first) == 3 and (first[1] != '0' or int(first[2]) < 65536):
            return 65534
    except (OSError, ValueError):
        pass
    return 0


def _meminfo(meminfo='/proc/meminfo'):
    out = {}
    try:
        with open(meminfo, encoding='ascii', errors='replace') as handle:
            for line in handle:
                key, _, rest = line.partition(':')
                parts = rest.split()
                if parts and parts[0].isdigit():
                    out[key] = int(parts[0]) * 1024
    except OSError:
        return {}
    return out


def limits(meminfo='/proc/meminfo'):
    """``(MemoryHigh, MemoryMax)`` in bytes from the machine's memory, or None when it cannot be read.

    Half of the memory before the installation is slowed down (its page cache taken back first), three quarters before
    it is stopped, and always 2 GiB left to Steam, the game and Decky. On a console (15.5 GB): 7.4 and 11.1 GiB — a
    FitGirl unpacker takes up to 5 GiB."""
    total = _meminfo(meminfo).get('MemTotal') or 0
    if total < 2 * GIB:
        return None
    high = max(GIB, total // 2)
    top = max(high + GIB // 2, total * 3 // 4)
    top = min(top, max(high, total - 2 * GIB))
    return high, top


def _tools():
    run, ctl = shutil.which('systemd-run'), shutil.which('systemctl')
    if not run or not ctl or not os.path.isdir(SYSTEMD_DIR):
        return None
    return run, ctl


def _user_name(uid):
    try:
        return pwd.getpwuid(int(uid)).pw_name
    except (KeyError, TypeError, ValueError):
        return str(int(uid))


def _identity(uid, gid):
    out = []
    if uid is not None:
        out.append(f'--uid={_user_name(uid)}')
    if gid is not None:
        out.append(f'--gid={int(gid)}')
    return out


def _plan(uid=None, gid=None):
    """The ``systemd-run`` words that work here, tried once on ``true``; None when a scope cannot be made."""
    if os.environ.get('GAMEDECK_NO_SCOPE') == '1' or _euid() != 0:
        return None
    tools = _tools()
    if not tools:
        return None
    key = (tools, uid, gid)
    with _LOCK:
        if key in _PLANS:
            return _PLANS[key]
    found = None
    for policy in (['-p', 'OOMPolicy=kill'], []):
        words = ['--scope', '--quiet', '--no-ask-password', *policy]
        probe = [tools[0], *words, '--collect', f'--unit={PREFIX}probe-{uuid.uuid4().hex[:8]}', *_identity(uid, gid), '--', 'true']
        try:
            ok = subprocess.run(probe, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                timeout=15).returncode == 0
        except (OSError, subprocess.SubprocessError):
            ok = False
        if ok:
            found = (tools, tuple(words))
            break
    with _LOCK:
        _PLANS[key] = found
    return found


def forget_plans():
    """Forgets what systemd-run was found to accept (a new trial at the next unit)."""
    with _LOCK:
        _PLANS.clear()


# ---- an installation behind a running game -------------------------------------------------------
# Measured on a console: 7-Zip extracting at 175 MB/s during a game cost it 10 to 14 stops of 17-27 ms
# in 20 s. The cause is the disk, not the processor: ``nice`` was there, the NVMe has no I/O scheduler (« none »: ``ionice``
# and ``IOWeight`` do nothing), the kernel's writeback threads rose from 4 to 45 % of a core and the disk's pressure from
# 0.4 to 4 %; the 7 GB written filled the page cache, which pushed the game's pages to the swap. While a game runs, every
# installation unit is therefore held, live (``systemctl set-property --runtime``: one started before the game too), by the
# cgroup's own limits, which act without a scheduler: a read and a write bandwidth on the disks it really uses (the disk
# behind the archive and behind the game's folder, by its kind), a ceiling of its memory that takes its page cache back
# first (less cache written ahead of the disk), and two cores. Everything is lifted when the game ends.
GAME_BANDWIDTH = {'nvme': ('96M', '48M'), 'ssd': ('64M', '40M'), 'hdd': ('32M', '24M')}
GAME_CPU = '200%'
# ``/run/`` holds the system's runtime files, but ``/run/media/`` is where udisks and SteamOS mount
# a microSD card or a USB disk — an archive or a game there is the user's and gets its disk's ceiling like ``/home``.
_SYSTEM_DIRS = ('/usr/', '/bin/', '/sbin/', '/lib/', '/lib32/', '/lib64/', '/opt/', '/proc/', '/sys/', '/dev/', '/etc/', '/run/')
_USER_MOUNTS = ('/run/media/',)
MOUNTINFO = '/proc/self/mountinfo'
SYS_BLOCK = '/sys/dev/block'
DEV = '/dev'


def game_memory_high(sizes):
    """The memory ceiling of a unit while a game runs: a sixth of the machine (2 GiB at least), never above its own."""
    if not sizes:
        return None
    total = sizes[1] * 4 // 3
    return min(sizes[0], max(2 * GIB, total // 6))


def _system_path(path):
    return path.startswith(_SYSTEM_DIRS) and not path.startswith(_USER_MOUNTS)


def io_paths(cmd):
    """The files and folders a command works on (the archive, ``-o<folder>``), never the programs nor the system's."""
    out = []
    for i, word in enumerate(str(x) for x in cmd or []):
        path = word[2:] if word.startswith('-o') and len(word) > 2 else word if i and word.startswith('/') else ''
        if not path or _system_path(path) or os.path.basename(path) in {'nice', 'ionice', 'choom'}:
            continue
        out.append(path)
    return out


def _sysfs_of(majmin):
    """The sysfs folder of a block device ``'major:minor'`` (its symlink resolved), '' when there is none."""
    if not majmin:
        return ''
    found = os.path.realpath(os.path.join(SYS_BLOCK, majmin))
    return found if os.path.isdir(found) else ''


def _number(path, device=False):
    """``'major:minor'`` of the filesystem holding ``path`` (``device``: of the block device ``path`` is)."""
    st = os.stat(path)
    dev = st.st_rdev if device else st.st_dev
    try:
        return f'{os.major(dev)}:{os.minor(dev)}'
    except (TypeError, ValueError):
        return ''


def _unescape(field):
    return re.sub(r'\\([0-7]{3})', lambda m: chr(int(m.group(1), 8)), field)


def _mount_of(path, mountinfo=None):
    """``(major:minor, source)`` of the mount that holds ``path`` (the deepest mount point above it, the last one mounted
    there winning), read from the kernel's mount table; ``('', '')`` when it cannot be read."""
    try:
        with open(mountinfo or MOUNTINFO, encoding='utf-8', errors='replace') as handle:
            lines = handle.read().splitlines()
    except OSError:
        return '', ''
    best, found = -1, ('', '')
    for line in lines:
        head, sep, tail = line.partition(' - ')
        fields, rest = head.split(), tail.split()
        if not sep or len(fields) < 5 or len(rest) < 2:
            continue
        point = _unescape(fields[4])
        inside = path == point or point == '/' or path.startswith(point.rstrip('/') + '/')
        if inside and len(point) >= best:
            best, found = len(point), (fields[2], _unescape(rest[1]))
    return found


def disk_of(path, mountinfo=None):
    """``('/dev/<whole disk>', kind)`` of the disk behind ``path`` (kind: nvme, ssd, hdd), or None.

    A path not made yet is the disk of its nearest folder that exists (the mount point at worst). The device is the one the
    folder's own number names; when that number is anonymous (Btrfs, a subvolume), the device the kernel's mount table
    gives for the mount holding the folder. A folder on no block device (tmpfs: a card not mounted) has no disk."""
    probe = path
    while probe and not os.path.exists(probe):
        parent = os.path.dirname(probe)
        probe = '' if parent == probe else parent
    if not probe:
        return None
    try:
        probe = os.path.realpath(probe)
        sysfs = _sysfs_of(_number(probe))
        if not sysfs:
            majmin, source = _mount_of(probe, mountinfo)
            sysfs = _sysfs_of(majmin)
            if not sysfs and source.startswith('/'):   # a device node (/dev/…); never tmpfs, overlay, host:/share
                sysfs = _sysfs_of(_number(source, device=True))
    except OSError:
        return None
    if not sysfs:
        return None
    if os.path.exists(os.path.join(sysfs, 'partition')):
        sysfs = os.path.dirname(sysfs)
    name = os.path.basename(sysfs)
    if not os.path.exists(os.path.join(DEV, name)):
        return None
    try:
        with open(os.path.join(sysfs, 'queue', 'rotational'), encoding='ascii') as handle:
            rotational = handle.read().strip() == '1'
    except OSError:
        rotational = False
    return f'/dev/{name}', 'hdd' if rotational else 'nvme' if name.startswith('nvme') else 'ssd'


def game_properties(disks, sizes, on):
    """The ``set-property`` words for a unit: held while a game runs (``on``), lifted after it."""
    if not on:
        words = ['IOReadBandwidthMax=', 'IOWriteBandwidthMax=', 'CPUQuota=']
        return words + ([f'MemoryHigh={sizes[0]}'] if sizes else [])
    words = []
    for device, kind in disks:
        read, write = GAME_BANDWIDTH.get(kind, GAME_BANDWIDTH['ssd'])
        words += [f'IOReadBandwidthMax={device} {read}', f'IOWriteBandwidthMax={device} {write}']
    high = game_memory_high(sizes)
    return words + [f'CPUQuota={GAME_CPU}'] + ([f'MemoryHigh={high}'] if high else [])


def set_game_mode(on):
    """A game started or ended: every installation unit held or lifted at once (each also checks at its next reading)."""
    with _LOCK:
        live = list(_LIVE.values())
    for scope in live:
        scope.want_game = bool(on)
    if live:
        threading.Thread(target=lambda: [scope.follow_game() for scope in live], name='gd-unit-game', daemon=True).start()
    return [scope.unit for scope in live]


class Scope:
    """One installation's unit: what the kernel said of its memory, and how to stop it."""

    def __init__(self, unit, systemctl, limits_, disks=()):
        self.unit, self.systemctl, self.limits = unit, systemctl, limits_
        self.cgroup = ''
        self.pid = 0
        self.oom_kills = 0
        self.peak = 0
        self.stopped = False
        self.disks = list(disks)          # The disks it reads and writes
        from .process_priority import game_running
        self.want_game = game_running()   # held from its start when a game already runs
        self.game = False                 # what the unit was last told
        self._follow = threading.Lock()

    def follow_game(self):
        """Tells the unit what ``want_game`` says, once it exists; True when its limits match."""
        if self.game == self.want_game:
            return True
        if self.stopped or not self.cgroup:
            return False
        with self._follow:
            want = self.want_game
            if self.game == want:
                return True
            try:
                ok = subprocess.run([self.systemctl, 'set-property', '--runtime', self.unit, *game_properties(self.disks, self.limits, want)],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10).returncode == 0
            except (OSError, subprocess.SubprocessError):
                ok = False
            if ok:
                self.game = want
            return ok

    def attach(self, pid):
        """The unit's cgroup, read from the process systemd-run became. It moves itself into the scope, then runs the
        command: read again by `sample` until it is there."""
        self.pid = int(pid or 0) or self.pid
        try:
            with open(f'/proc/{self.pid}/cgroup', encoding='utf-8', errors='replace') as handle:
                for line in handle:
                    if line.startswith('0::'):
                        path = line[3:].strip()
                        if path.endswith('/' + self.unit):
                            self.cgroup = '/sys/fs/cgroup' + path
        except (OSError, ValueError):
            pass
        return self.cgroup

    def sample(self):
        """Reads the unit's memory events; True once the kernel killed one of its processes for lack of memory."""
        if not self.cgroup and self.pid:
            self.attach(self.pid)
        if not self.cgroup and os.path.isdir(os.path.join(SLICE, self.unit)):
            self.cgroup = os.path.join(SLICE, self.unit)   # A unit of the system manager is in system.slice
        if not self.cgroup:
            return self.oom_kills > 0
        if self.game != self.want_game:
            self.follow_game()   # Held or lifted as soon as the unit exists
        try:
            with open(os.path.join(self.cgroup, 'memory.events'), encoding='ascii') as handle:
                for line in handle:
                    name, _, value = line.partition(' ')
                    if name in ('oom_kill', 'oom_group_kill') and value.strip().isdigit():
                        self.oom_kills = max(self.oom_kills, int(value))
        except OSError:
            pass
        for name in ('memory.peak', 'memory.current'):
            try:
                with open(os.path.join(self.cgroup, name), encoding='ascii') as handle:
                    self.peak = max(self.peak, int(handle.read().split()[0]))
                break
            except (OSError, ValueError, IndexError):
                continue
        return self.oom_kills > 0

    def _result(self):
        try:
            out = subprocess.run([self.systemctl, 'show', '--property=Result', '--value', self.unit], capture_output=True,
                                 text=True, timeout=10)
            return out.stdout.strip() if out.returncode == 0 else ''
        except (OSError, subprocess.SubprocessError):
            return ''

    def verdict(self, returncode, cancelled=False):
        """``{'memory_killed': True, 'memory_peak': …}`` when the installation ended for lack of memory, else {}."""
        self.sample()
        if cancelled or self.stopped:
            return {}
        killed = self.oom_kills > 0 or self._result() == 'oom-kill'
        return {'memory_killed': True, 'memory_peak': self.peak} if killed else {}

    def watch(self, every=0.5, alive=None):
        """The unit's memory read
        every half second by a small thread until the unit is gone (or ``alive()`` says no); returns what stops it."""
        done = threading.Event()

        def run():
            seen = False
            while not done.wait(every):
                self.sample()
                seen = seen or bool(self.cgroup)
                if (alive is not None and not alive()) or (seen and not os.path.isdir(self.cgroup)):
                    break
        threading.Thread(target=run, name=f'gd-unit-{self.unit[-12:]}', daemon=True).start()
        return done.set

    def tick(self, stop_process):
        """Each second of a setup: True (and everything stopped) once the kernel killed one of its processes."""
        if not self.sample():
            return False
        self.stop()
        stop_process()
        return True

    def result(self, answer):
        """The setup's answer, or — when the lack of memory ended it — the same, said in plain words (``memory_killed``)."""
        memory = self.verdict(answer.get('exit_code'))
        if not memory:
            return answer
        from .i18n import tr
        from .install_memory import STOPPED
        return {**answer, **memory, 'ok': False, 'error': tr(*STOPPED)}

    def stop(self):
        """Stops every process of the unit (the setup, Wine, its unpacker), whatever it forked."""
        self.stopped = True
        try:
            subprocess.run([self.systemctl, 'kill', '--signal=SIGKILL', self.unit], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        except (OSError, subprocess.SubprocessError):
            pass

    def close(self):
        """Forgets the unit: a unit ended by the lack of memory stays « failed » until it is reset."""
        try:
            subprocess.run([self.systemctl, 'reset-failed', self.unit], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
        with _LOCK:
            _LIVE.pop(self.unit, None)


class _NoUnit:
    """Where no unit could be made: the old way, every call a no-op."""

    def attach(self, pid):
        return ''

    def tick(self, stop_process):
        return False

    def result(self, answer):
        return answer

    def stop(self):
        return None

    def close(self):
        return None


NO_UNIT = _NoUnit()


def wrap(cmd, *, job='', uid=None, gid=None, meminfo='/proc/meminfo'):
    """``(argv, Scope)`` to run ``cmd`` in its own unit, ``(cmd, None)`` when that cannot be done here.

    ``uid``/``gid``: the user the command runs as — systemd-run sets it after making the scope (the scope must be asked
    of the system manager as root); the caller then starts the argv as root."""
    cmd = [str(x) for x in cmd]
    sizes = limits(meminfo)
    plan = _plan(uid, gid) if sizes else None
    if not plan:
        return cmd, None
    (run, ctl), words = plan
    ceiling = trial_ceiling(job) if job else None
    if ceiling:
        sizes = (min(sizes[0], ceiling), min(sizes[1], ceiling))   # A trial run, this job's first try only
    tag = _UNIT_CHARS.sub('-', str(job or 'job'))[:24].strip('-') or 'job'
    unit = f'{PREFIX}{tag}-{uuid.uuid4().hex[:6]}.scope'
    choom = shutil.which('choom')
    # MemorySwapMax=0 — a console has 16 GB of swap, where the unit went instead of being stopped
    argv = [run, *words, f'--unit={unit}', '--description=GameDeck installation', '-p', f'MemoryHigh={sizes[0]}',
            '-p', f'MemoryMax={sizes[1]}', '-p', 'MemorySwapMax=0', '-p', 'TimeoutStopSec=10', *_identity(uid, gid), '--',
            *([choom, '-n', str(OOM_SCORE), '--'] if choom else []), *cmd]
    disks = []
    for path in io_paths(cmd):
        found = disk_of(path)
        if found and found not in disks:
            disks.append(found)
    scope = Scope(unit, ctl, sizes, disks)
    with _LOCK:
        _LIVE[unit] = scope
    return argv, scope


def scoped_calls(user, job=''):
    """``popen``/``run`` like ``user.popen``/``user.run`` (the Decky user's command, ``runuser`` included), each call in
    its own unit; ``scopes`` keeps them so the caller can ask whether the lack of memory stopped one."""
    scopes = []

    def argv(cmd, kwargs):
        if user is not None:
            kwargs['env'] = user.env(kwargs.pop('env', None))
            cmd = user.command(cmd, env=kwargs['env'])
            if getattr(user, 'privileged', False) and cmd and os.path.basename(cmd[0]) == 'runuser' and '--' in cmd:
                # runuser opens a PAM session (pam_systemd): logind would move the tool into a session scope of its own,
                # out of this unit. systemd-run sets the user itself instead.
                out, scope = wrap(cmd[cmd.index('--') + 1:], job=job, uid=user.uid, gid=user.gid)
                if scope is not None:
                    scopes.append(scope)
                    return out, scope
                return cmd, None
        out, scope = wrap(cmd, job=job)
        if scope is not None:
            scopes.append(scope)
        return out, scope

    def possible():
        return bool(limits() and _plan())

    def popen(cmd, **kwargs):
        if not possible():
            return user.popen(cmd, **kwargs) if user is not None else subprocess.Popen(cmd, **kwargs)
        out, scope = argv(cmd, kwargs)
        proc = subprocess.Popen(out, **kwargs)
        if scope is not None:
            scope.attach(proc.pid)
            scope.watch(alive=lambda: proc.poll() is None)   # Its peak read while it runs, not once it is gone
        return proc

    def run(cmd, **kwargs):
        if not possible():
            return user.run(cmd, **kwargs) if user is not None else subprocess.run(cmd, **kwargs)
        out, scope = argv(cmd, kwargs)
        stop = scope.watch() if scope is not None else None   # Its peak read while it runs
        try:
            return subprocess.run(out, **kwargs)
        finally:
            if stop is not None:
                stop()
            if scope is not None:
                scope.sample()

    return popen, run, scopes


def memory_verdict(scopes, cancelled=False):
    """The verdict of the last unit that ended for lack of memory, {} when none did; every unit is then forgotten."""
    found = {}
    for scope in scopes:
        found = scope.verdict(None, cancelled) or found
        scope.close()
    scopes.clear()
    return found


def stop_all():
    """At GameDeck's unload: the installations it started do not outlive it. Returns the units stopped."""
    with _LOCK:
        live = list(_LIVE.values())
    for scope in live:
        scope.stop()
        scope.close()
    return [scope.unit for scope in live]


def sweep(logs=None):
    """At GameDeck's start: stops the installation units a previous run left (a crash, a SIGKILL of the backend)."""
    if _euid() != 0 or not _tools():
        return []
    ctl = _tools()[1]
    try:
        out = subprocess.run([ctl, 'list-units', '--all', '--plain', '--no-legend', '--type=scope', PREFIX + '*'],
                             capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return []
    with _LOCK:
        mine = set(_LIVE)
    found = []
    for line in (out.stdout or '').splitlines():
        name = (line.split() or [''])[0].lstrip('●').strip()
        if name.startswith(PREFIX) and name.endswith('.scope') and name not in mine:
            scope = Scope(name, ctl, None)
            scope.stop()
            scope.close()
            found.append(name)
    if found and logs is not None:
        try:
            logs.add('warning', f'installations laissées par le lancement précédent arrêtées : {len(found)}')
        except Exception:
            pass
    return found


__all__ = ['GAME_BANDWIDTH', 'NO_UNIT', 'PREFIX', 'Scope', 'TRIAL_FLOOR', 'clear_trial_ceiling', 'disk_of', 'forget_plans', 'game_memory_high',
           'game_properties', 'io_paths', 'limits', 'memory_verdict', 'scoped_calls', 'set_game_mode', 'set_trial_ceiling', 'stop_all', 'sweep',
           'trial_ceiling', 'wrap']
