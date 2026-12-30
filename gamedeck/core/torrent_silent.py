"""A torrent that receives nothing is told to whoever can take another way to download.

Left open with the direct links: a link that fails stops on an error, and the next way of the release is taken;
a torrent without a source fails nothing — it waits, and its line says « Recherche des métadonnées et des pairs » for as
long as one looks at it.

A torrent is silent when it is a first install that qBittorrent is really trying to fetch (metadata asked, or download
started), without a byte received and without a seed after a quarter of an hour of activity. That time is qBittorrent's
own `time_active`: a pause, a place in its queue or a console asleep do not count, and a torrent whose time is unknown
is never called silent. It is told once (`method_asked_at`). What is done with it belongs to
`domains/install_next_method`; when no other way can be taken alone the torrent goes on waiting, as before.
"""
import time

SILENT_AFTER = 900
TRYING = ('metaDL', 'forcedMetaDL', 'stalledDL', 'downloading', 'forcedDL')


def silent(job):
    """True for a first install by torrent that received nothing after `SILENT_AFTER` seconds of trying."""
    if not isinstance(job, dict) or job.get('type') != 'torrent' or job.get('status') != 'downloading':
        return False
    if job.get('operation') != 'install' or job.get('update_mode') or job.get('repair_mode') or job.get('adopted_external_update'):
        return False
    if str(job.get('state') or '') not in TRYING:
        return False
    try:
        if int(job.get('downloaded') or 0) > 0 or float(job.get('progress') or 0) > 0 or int(job.get('num_seeds') or 0) > 0:
            return False
        return int(job.get('time_active') or 0) >= SILENT_AFTER
    except (TypeError, ValueError):
        return False


def watch(pipe, rows):
    """After each reading of qBittorrent: every torrent that has just become silent is told, once. Returns `rows`."""
    asked = getattr(pipe, 'method_failed_cb', None)
    if not callable(asked):
        return rows
    for job in rows or []:
        try:
            if silent(job) and not job.get('method_asked_at'):
                pipe._patch(job['id'], method_asked_at=int(time.time()))
                asked(job['id'])
        except Exception:
            pass
    return rows
