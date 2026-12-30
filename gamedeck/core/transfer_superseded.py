"""A transfer that failed for a game installed since leaves the list.

Seen on a console: three lines « Duck Game · Erreur · Accès refusé par l'hébergeur ou lien
expiré · relance depuis la fiche du jeu, ou choisis une autre méthode » stayed in « Téléchargements », counted as
« 3 à vérifier », while the game had been installed since by another way. Nothing was left to do with them.

When a first install ends, and once at startup, the lines of the same game that are older, stopped on an error and
hold no byte are cancelled as « Annuler » would — their empty folder goes with them. Never an update, a repair, a
package that is not the whole game, a line that received something, nor one that failed after the game was installed.
"""
import os
import time

WHOLE = ('', 'unknown', 'full')
MAX_SEEN, MAX_SWEPT = 64, 32


def nothing_arrived(pipe, job):
    """The failed transfer holds no byte: no volume done, no progress, nothing but empty files in its folder."""
    if job.get('direct_completed') or job.get('part_files') or job.get('content_path'):
        return False
    try:
        if float(job.get('progress') or 0) > 0:
            return False
        folder = pipe._staging_dir(job)
        if folder is None:
            return False
        with os.scandir(folder) as entries:
            for index, entry in enumerate(entries):
                if index >= MAX_SEEN or entry.is_dir(follow_symlinks=False) or entry.stat(follow_symlinks=False).st_size > 0:
                    return False
    except FileNotFoundError:
        return True
    except (OSError, TypeError, ValueError):
        return False
    return True


def first_install(job):
    """A first install of the whole game from the catalogue: not an update, a repair, nor a package added to a game."""
    if not isinstance(job, dict) or job.get('type') not in ('direct', 'torrent') or job.get('operation') != 'install':
        return False
    if job.get('update_mode') or job.get('repair_mode') or job.get('adopted_external_update'):
        return False
    if str(job.get('content_kind') or '') not in WHOLE or str(job.get('package_type') or '') not in ('', 'full_game'):
        return False
    return isinstance(job.get('catalog_id'), str) and bool(job['catalog_id'])


def _when(job, key):
    try:
        return max(0, int(float(job.get(key) or 0)))
    except (TypeError, ValueError, OverflowError):
        return 0


def superseded(pipe, done, rows, now=time.time):
    """The lines `done` — an install that ended — leaves without an object."""
    if not first_install(done) or done.get('status') != 'installed':
        return []
    ended = _when(done, 'completed_at') or int(now())
    found = []
    for row in rows if isinstance(rows, list) else []:
        if not first_install(row) or row.get('status') != 'error' or row.get('id') == done.get('id') or not isinstance(row.get('id'), str):
            continue
        if row['catalog_id'] != done['catalog_id'] or _when(row, 'created_at') > ended or not nothing_arrived(pipe, row):
            continue
        found.append(row['id'])
    return found[:MAX_SWEPT]


def sweep(pipe, done):
    """Cancels them. Returns their identifiers; never raises: the install that ended stays an install that ended."""
    try:
        done = pipe.get(done.get('id'), False) or done
        gone = [jid for jid in superseded(pipe, done, pipe.store.load()) if (pipe.cancel(jid, True) or {}).get('ok')]
        if gone:
            pipe._log('info', f"transferts : {len(gone)} ligne(s) en erreur de « {str(done.get('title') or done['catalog_id'])[:80]} » retirée(s) — le jeu est installé depuis")
        return gone
    except Exception:
        return []


def sweep_all(pipe):
    """Once at startup: for each game, what its latest install that ended leaves without an object."""
    latest = {}
    for row in pipe.store.load():
        if first_install(row) and row.get('status') == 'installed' and _when(row, 'completed_at') >= _when(latest.get(row['catalog_id'], {}), 'completed_at'):
            latest[row['catalog_id']] = row
    return [jid for done in list(latest.values())[:MAX_SEEN] for jid in sweep(pipe, done)]
