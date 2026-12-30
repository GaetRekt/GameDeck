"""The end of a game update, said to the player, and the copy an automatic update keeps.

An update the catalogue's synchronisation applies by itself keeps the version it replaces (`automatic_copy`); the copy goes
after `AUTOMATIC_COPY_DAYS` (`expire_automatic_copies`). One whose copy does not fit is not applied (`no_room_for_copy`).
The end of any update line, done or failed, is written once in the history (`update_outcome`, `say_update`); a trial run
never is. Used by the TorrentPipeline mixins (`pipe` is the pipeline).
"""
import shutil
import time

from .i18n import tr
from .redaction import redact_text

AUTOMATIC_COPY_DAYS = 14     # how long the copy an automatic update kept stays (a 94 % full disk gets its room back)
_RUNNING = {'queued', 'downloading', 'verifying', 'installing', 'paused', 'installed', 'awaiting-finalize', 'installer-launched'}


def update_outcome(job):
    """« ok » when an update line is installed, « error:<text> » when it stopped with an error; None otherwise (not an
    update, a trial run, or still running). The key changes with the error, so each new failure is said once."""
    if not isinstance(job, dict) or not job.get('update_mode') or job.get('trial') is True:
        return None
    if job.get('status') == 'installed':
        return 'ok'
    error = str(job.get('error') or '').strip()
    return 'error:' + error[:160] if error and job.get('status') not in _RUNNING else None


def mark_outcome(row, box):
    """Inside the line's write: notes its end once in ``update_said`` (and in ``box['said']`` for the caller to say it);
    a line tried again forgets it, so its next end is said again."""
    outcome = update_outcome(row)
    if outcome and row.get('update_said') != outcome:
        row['update_said'] = box['said'] = outcome
    elif row.get('update_said') and row.get('status') in ('queued', 'downloading', 'verifying', 'installing'):
        row.pop('update_said')


def said_after(pipe, box):
    """After the line's write, outside its lock: the end noted by `mark_outcome` is said; the line is returned."""
    if box.get('said') and hasattr(pipe, '_say_update'):
        pipe._say_update(box['job'], 'ok' if box['said'] == 'ok' else 'error')
    return box.get('job')


def say_update(pipe, job, outcome):
    """What happened to an update, in the history the player reads (Catalogue › Historique): the versions, whether
    it was automatic, and the copy kept to go back — or that it failed and the game stayed as it was. No toast."""
    history = getattr(pipe, 'event_history', None)
    if history is None or not outcome:
        return
    before, after = str(job.get('update_from_version') or '?'), str(job.get('version') or '?')
    parts = [f'{before} → {after}']
    if job.get('automatic_update') is True:
        parts.append(tr('Mise à jour automatique', 'Automatic update'))
    if outcome == 'ok':
        if job.get('update_snapshot'):
            parts.append(tr(f'Copie de retour gardée {AUTOMATIC_COPY_DAYS} jours', f'Copy to go back to kept {AUTOMATIC_COPY_DAYS} days')
                         if job.get('automatic_update') is True else tr('Copie de retour gardée', 'Copy to go back to kept'))
    else:
        parts.append(tr(f'Non appliquée : le jeu reste en version {before}', f'Not applied: the game stays at version {before}'))
        parts.append(str(job.get('error') or '')[:600])
    try:
        history.add('update', status='ok' if outcome == 'ok' else 'error', catalog_id=job.get('catalog_id') or '',
                    game_id=job.get('update_target_game_id') or job.get('installed_game_id') or '', title=job.get('title') or '',
                    provider=job.get('provider') or '', detail=' · '.join(p for p in parts if p))
    except Exception as exc:
        pipe._log('warning', f'update history: {redact_text(exc)}')


def expire_automatic_copies(pipe, now=None, days=AUTOMATIC_COPY_DAYS):
    """The copy an automatic update kept goes after `days`: a broken update shows at the first plays, and the disk
    gets the room of the former version back. A copy the setting « Copie avant mise à jour » asked for stays."""
    limit = (time.time() if now is None else now) - days * 86400
    gone = 0
    for row in pipe.update_safety.list_snapshots():
        if (row.get('metadata') or {}).get('automatic') is True and 0 < float(row.get('created_at') or 0) < limit:
            shutil.rmtree(pipe.update_safety.snapshots / row['id'], ignore_errors=True)
            gone += 1
    return gone


def automatic_copy(pipe, j):
    """An update the catalogue's synchronisation started by itself (`automatic_update`), applied without the player
    (`_automatic_jobs`): the files it replaces are kept as the copy to go back to. On the game's own disk they are
    moved, not copied, so the copy costs no more room than the old version already took; elsewhere the copy must fit,
    or the update waits for the player. An update the player applies follows the setting."""
    j = j if isinstance(j, dict) else {}
    # decided when the install started (torrent_install.install), kept while an installer applies it later
    return j.get('automatic_update') is True and (j.get('id') in getattr(pipe, '_automatic_jobs', ()) or j.get('automatic_apply') is True)


def automatic_start(pipe, jid, automatic):
    """Whether an install is automatic is decided when it starts, and carried to an apply made
    later in another thread (an Inno setup installed aside, a YSI installer): the job stays among `_automatic_jobs` while its
    installer runs, and says it itself (`automatic_apply`, read after a restart too). The player's own install clears both."""
    (pipe._automatic_jobs.add if automatic else pipe._automatic_jobs.discard)(jid)
    try:
        pipe._patch(jid, automatic_apply=bool(automatic))
    except Exception:
        pass   # a job the store does not know: the install says so


def automatic_end(pipe, jid, automatic, result):
    """The decision is let go when the install ends, unless an installer still runs and applies the update later."""
    if not (automatic and isinstance(result, dict) and result.get('ok') and result.get('installing') is True):
        pipe._automatic_jobs.discard(jid)


def no_room_for_copy(safety, plan, meta):
    """An automatic update whose copy of the current version does not fit is not applied: the game stays as it is, the
    line says why, and « Appliquer la mise à jour » applies it at the player's word (with the copy only if the setting
    asks for it)."""
    try:
        safety.ensure_space(plan)
    except RuntimeError as exc:
        version = str(meta.get('from_version') or '').strip()
        raise RuntimeError(tr('Mise à jour automatique non appliquée : pas assez de place pour garder la version actuelle en copie de retour. '
                              + (f'Le jeu reste en version {version}. ' if version else 'Le jeu reste tel quel. ')
                              + '« Appliquer la mise à jour » la fait sans attendre. (' + str(exc) + ')',
                              'Automatic update not applied: not enough room to keep the current version as a copy to go back to. '
                              + (f'The game stays at version {version}. ' if version else 'The game stays as it is. ')
                              + '“Apply the update” does it now. (' + str(exc) + ')')) from exc


def expire_copies(app):
    """At each synchronisation of the catalogue, before its updates: the copies past their days go; a failure is noted."""
    try:
        return expire_automatic_copies(app.torrent_pipeline)
    except Exception as exc:
        app.logs.add('warning', f'copies de retour : {redact_text(exc)}')
        return 0
