"""qBittorrent does not answer: its lines say so, and the journal says it once in a while.

A line went on showing the last speed for as long as qBittorrent was stopped, and each reading — every second and a half
— wrote « qBittorrent injoignable »: the 300 lines of the journal held nothing else after a few minutes. After
fifteen seconds of silence the speeds are zero and the lines say why; after thirty the managed service is started
again when it is not running. Everything comes back by itself with the first answer.
"""
import time

from .i18n import tr
from .redaction import redact_text

SAID_S, STARTED_S, LOG_EVERY_S, START_EVERY_S = 15.0, 30.0, 300.0, 300.0


def _words():
    return tr('Téléchargeur injoignable · nouvel essai automatique', 'Downloader unreachable · trying again by itself')


def answered(pipe):
    pipe._qbit_silence = None


def unreachable(pipe, rows, error, clock=time.monotonic):
    """Called for each reading that failed. Returns the rows to show."""
    from .torrent_shared import TRANSFER_STATES
    now = clock()
    silence = getattr(pipe, '_qbit_silence', None)
    if silence is None:
        silence = pipe._qbit_silence = {'since': now, 'started': None}
    logged = getattr(pipe, '_qbit_silence_logged', None)
    if logged is None or now - logged >= LOG_EVERY_S:
        pipe._qbit_silence_logged = now
        pipe._log('error', f'qBittorrent injoignable : {redact_text(error)}')
    waited = now - silence['since']
    if waited >= STARTED_S and (silence['started'] is None or now - silence['started'] >= START_EVERY_S):
        silence['started'] = now
        start = getattr(pipe.qbit, 'ensure_running', None)
        if callable(start):
            try:
                start()   # Does nothing for a qBittorrent of the player's own, one that runs, or one systemd looks after
            except Exception as exc:
                pipe._log('warning', f'qBittorrent : relance impossible ({type(exc).__name__})')
    if waited < SAID_S:
        return rows

    def concerned(job):
        return job.get('type') == 'torrent' and job.get('status') in ('queued', 'downloading') and not job.get('debrid_check') and not job.get('qbit_silent')
    if not any(concerned(job) for job in rows):
        return rows

    def mark(data):
        for job in data:
            if concerned(job) and job.get('status') in TRANSFER_STATES:
                job.update(qbit_silent=True, dlspeed=0, upspeed=0, eta=0, install_message=_words())
        return data
    return pipe.store.mutate(mark)


__all__ = ['answered', 'unreachable']
