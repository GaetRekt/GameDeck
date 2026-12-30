"""An extraction that does not fit on the disk waits for the room, then starts again by itself.

An archive whose unpacked size did not fit stopped its installation with « Espace insuffisant pour extraire ». Freeing room
(uninstalling a game) changed nothing until the player came back to the line, and the line did not say how much was missing.

The line now keeps what the extraction needs (``room_need``, in bytes, reserve included) and where (``room_dest``). It says
how much is missing, and the automatic installation starts again by itself once the disk of the destination has that room:
it is checked after each uninstallation and at each reading of the transfers (``room_short``). « Réessayer » starts it at once.

A refusal before anything is written costs nothing and may come back as often as needed. An extraction that fitted at its
start but still ran out of room (another transfer or a game wrote on the disk meanwhile) asks a tenth more the next time;
after ``RETRIES`` such stops the line waits for the player.

A setup refused before it starts (``installer_space``) waits the same way; its line (``room_kind`` « install »)
says « Espace insuffisant : X Go nécessaires, Y Go libres » rather than speaking of an extraction.
"""
import shutil
import time
from pathlib import Path

from .i18n import tr

RETRIES = 3
SAY_STEP = 100 * 1000 ** 2      # the line is rewritten when the free space moves by this much


class RoomShort(RuntimeError):
    """An extraction refused, or stopped, for lack of room on the disk of ``dest``."""

    def __init__(self, message, need=0, free=0, dest='', during=False, kind='extract'):
        super().__init__(message)
        self.need, self.free, self.dest, self.during = int(need or 0), int(free or 0), str(dest or ''), bool(during)
        self.kind = 'install' if kind == 'install' else 'extract'


def gb(value):
    """« 12,3 Go » / « 12.3 GB », as Steam writes sizes in the console's language."""
    text = f'{max(0, int(value or 0)) / 1000 ** 3:.1f}'
    return tr(text.replace('.', ',') + ' Go', text + ' GB')


def free_at(dest):
    """The free bytes on the disk that holds ``dest`` (its nearest existing parent), or None."""
    path = Path(str(dest or ''))
    if not str(dest or ''):
        return None
    while not path.exists() and path != path.parent:
        path = path.parent
    try:
        return int(shutil.disk_usage(path).free)
    except OSError:
        return None


def waiting_sentence(need, free, kind='extract'):
    missing = max(0, int(need) - int(free))
    if kind == 'install':
        from .installer_space import short_sentence
        return short_sentence(need, free)
    return tr(f'Pas assez de place pour extraire : il manque {gb(missing)} ({gb(need)} nécessaires, {gb(free)} libres). '
              'L’installation reprend seule dès que la place est libérée ; l’archive téléchargée est gardée.',
              f'Not enough room to extract: {gb(missing)} missing ({gb(need)} needed, {gb(free)} free). '
              'The installation starts again by itself once the room is freed; the downloaded archive is kept.')


def player_sentence(need, free, kind='extract'):
    missing = max(0, int(need) - int(free))
    if kind == 'install':
        return tr(f'Espace insuffisant : {gb(need)} nécessaires, {gb(free)} libres (il manque {gb(missing)}). Libérer de la place, puis « Réessayer ».',
                  f'Not enough space: {gb(need)} needed, {gb(free)} free ({gb(missing)} missing). Free some room, then « Retry ».')
    return tr(f'L’extraction a manqué de place plusieurs fois : il manque {gb(missing)}. Libérer de la place, puis « Réessayer ».',
              f'The extraction ran out of room several times: {gb(missing)} missing. Free some room, then « Retry ».')


def room_answer(pipeline, job_id, exc):
    """The answer of ``install`` for an extraction refused or stopped for lack of room (the line set to wait for it);
    None for any other failure, or when the size it needs is unknown."""
    if not isinstance(exc, RoomShort):
        return None
    job = pipeline.get(job_id, False) or {}
    need = max(int(exc.need or 0), int(job.get('room_need') or 0) if exc.during else 0)
    if exc.during:
        need = int(need * 1.1)
    if need <= 0:
        return None
    free = free_at(exc.dest)
    free = int(exc.free if free is None else free)
    stops = int(job.get('room_stops') or 0) + (1 if exc.during else 0)
    common = dict(status='ready', extracting=False, install_progress_indeterminate=False, install_queued=False,
                  room_need=need, room_dest=exc.dest, room_free=free, room_stops=stops, room_kind=exc.kind,
                  room_since=float(job.get('room_since') or time.time()))
    pipeline._trace_install(job_id, 'install-room', 'Extraction en attente de place', need=need, free=free, stops=stops,
                            during=exc.during)
    if stops > RETRIES:
        message = player_sentence(need, free, exc.kind)
        pipeline._patch(job_id, error=message, install_message=message, auto_install_attempted_at=time.time(), **common)
    else:
        message = waiting_sentence(need, free, exc.kind)
        pipeline._patch(job_id, error=None, install_message=message, auto_install_requested=True, auto_install_attempted_at=0, **common)
    return {'ok': False, 'room_short': True, 'error': message, 'room_need': need, 'room_free': free}


def waits_for_room(job):
    """A line set aside for lack of room and still to be started by itself."""
    job = job if isinstance(job, dict) else {}
    return (int(job.get('room_need') or 0) > 0 and job.get('status') == 'ready' and not job.get('error')
            and job.get('auto_install_requested') is True and not job.get('auto_install_attempted_at'))


def room_short(job):
    """The free bytes while a line waiting for room still lacks it; None when it may start (or does not wait)."""
    if not waits_for_room(job):
        return None
    free = free_at(job.get('room_dest'))
    if free is None:
        return None
    return free if free < int(job['room_need']) else None


def say_room_waiting(pipeline, job_id, free):
    """Rewrites the line when the free space has moved enough to change what it says."""
    job = pipeline.get(job_id, False) or {}
    if abs(int(job.get('room_free') or 0) - int(free)) < SAY_STEP and job.get('install_message'):
        return
    pipeline._patch(job_id, room_free=int(free), install_message=waiting_sentence(int(job.get('room_need') or 0), int(free), job.get('room_kind') or 'extract'))


def forget_room(pipeline, job_id):
    """An installation that starts again clears what the last refusal said; a new one says it again."""
    job = pipeline.get(job_id, False) or {}
    if int(job.get('room_need') or 0) > 0 or job.get('room_stops'):
        keep = int(job.get('room_stops') or 0)
        pipeline._patch(job_id, room_need=0, room_dest='', room_free=0, room_since=0, room_stops=keep, room_kind='')


__all__ = ['RETRIES', 'RoomShort', 'forget_room', 'free_at', 'gb', 'player_sentence', 'room_answer', 'room_short',
           'say_room_waiting', 'waiting_sentence', 'waits_for_room']
