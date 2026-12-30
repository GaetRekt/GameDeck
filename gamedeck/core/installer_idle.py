"""A setup is stopped when it no longer works, never because it takes long.

A repack's setup (FitGirl, its xtool decoder busy on every core) was stopped after two hours by a total limit while it was
still unpacking, on a machine that another task kept busy: the line said « Délai de l'installeur dépassé ; voir son
journal », a log nobody reads from the couch, and the half-written game folder stayed on the disk.

The setup is now watched through its own process tree (``InstallerActivity``): processor time and bytes written. As long as
either moves, it runs, however long it takes. It is stopped only after ``IDLE_LIMIT_S`` without either — a setup waiting on a
window nobody can see. When the tree cannot be measured at all, the old total limit stays the only bound. After such a stop
the folder the setup was writing (a first installation, marked as this job's) is removed, the downloaded archive is kept, and
the line says it in plain words.
"""
import json
import shutil
import time
from pathlib import Path

from .i18n import tr

IDLE_LIMIT_S = 20 * 60
SAMPLE_S = 10.0
CPU_BUSY = 2.0                  # percent of one core, the whole tree
WRITE_BUSY = 64 * 1024          # bytes written to storage between two samples


def busy(sample):
    """Whether one activity sample shows work: processor time or real writes."""
    return float(sample.get('cpu_percent') or 0) >= CPU_BUSY or int(sample.get('write_bytes') or 0) >= WRITE_BUSY


class IdleWatch:
    """``expired()`` turns true after ``limit`` seconds without work, or after ``blind_limit`` seconds without any measure."""

    def __init__(self, probe, limit=IDLE_LIMIT_S, blind_limit=7200, clock=time.monotonic, every=None):
        self.probe, self.limit, self.blind_limit, self.clock = probe, limit, blind_limit, clock
        self.every = min(SAMPLE_S, max(0.2, limit / 5)) if every is None else every
        now = clock()
        self.active_at, self.sampled_at, self.blind_since = now, now, None
        try:
            if probe is not None:
                probe.sample()      # the first reading only sets the counters; the next one measures
            else:
                self.blind_since = now
        except Exception:
            self.blind_since = now

    def expired(self):
        now = self.clock()
        if now - self.sampled_at < self.every:
            return self._over(now)
        self.sampled_at = now
        try:
            sample = self.probe.sample() if self.probe is not None else {'available': False}
        except Exception:
            sample = {'available': False}
        if not isinstance(sample, dict) or not sample.get('available'):
            if self.blind_since is None:
                self.blind_since = now
        else:
            self.blind_since = None
            if busy(sample):
                self.active_at = now
        return self._over(now)

    def _over(self, now):
        if self.blind_since is not None:
            return now - self.blind_since >= self.blind_limit and now - self.active_at >= self.limit
        return now - self.active_at >= self.limit

    def quiet_for(self):
        return max(0, int(self.clock() - self.active_at))


def minutes(seconds):
    return max(1, int(seconds) // 60)


class IdleStopped(RuntimeError):
    """A setup stopped because it no longer worked; ``line`` is what the transfer line says."""

    def __init__(self, message, line):
        super().__init__(message)
        self.line = line


def remove_partial(folder, job_id, marker_name):
    """Removes the folder a first installation was writing, only when it carries this job's mark. True when removed."""
    folder = Path(str(folder or ''))
    marker = folder / marker_name
    try:
        if not str(folder) or folder.is_symlink() or not folder.is_dir() or marker.is_symlink() or not marker.is_file():
            return False
        if json.loads(marker.read_text()) != {'schema': 1, 'job_id': job_id}:
            return False
    except (OSError, ValueError):
        return False
    shutil.rmtree(folder, ignore_errors=True)
    return not folder.exists()


def stopped_idle(pipe, job_id, temp, result, marker_name):
    """The failure for a setup stopped for inactivity: its partial folder removed (first installation), the line said."""
    quiet = minutes(result.get('idle_seconds') or IDLE_LIMIT_S)
    job = pipe.get(job_id, False) or {}
    from .install_cancel import holds_a_game
    folder = temp.get('install_dir')
    removed = not job.get('update_mode') and not (folder and holds_a_game(pipe, folder, job)) and remove_partial(temp.get('install_dir'), job_id, marker_name)
    pipe._trace_install(job_id, 'installer-idle', 'Installeur arrêté : plus aucune activité', idle_minutes=quiet, partial_removed=removed)
    if removed:
        message = tr(f'L’installeur ne travaillait plus depuis {quiet} min (ni calcul ni écriture) : il a été arrêté et le dossier '
                     'qu’il avait commencé est retiré. L’archive téléchargée est gardée : « Réessayer l’installation » le relance.',
                     f'The setup had not worked for {quiet} min (no computing, no writing): it was stopped and the folder it had started '
                     'is removed. The downloaded archive is kept: « Retry the install » starts it again.')
        line = tr('Installeur arrêté · dossier partiel retiré', 'Setup stopped · partial folder removed')
    else:
        message = tr(f'L’installeur ne travaillait plus depuis {quiet} min (ni calcul ni écriture) : il a été arrêté. '
                     'L’archive téléchargée est gardée : « Réessayer l’installation » le relance.',
                     f'The setup had not worked for {quiet} min (no computing, no writing): it was stopped. '
                     'The downloaded archive is kept: « Retry the install » starts it again.')
        line = tr('Installeur arrêté · archive gardée', 'Setup stopped · archive kept')
    return IdleStopped(message, line)


__all__ = ['CPU_BUSY', 'IDLE_LIMIT_S', 'IdleStopped', 'IdleWatch', 'WRITE_BUSY', 'busy', 'remove_partial', 'stopped_idle']
