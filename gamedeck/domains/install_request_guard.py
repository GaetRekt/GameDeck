"""An install request asked twice, late, or after the game was removed.

``install_catalog`` called from outside (Decky Toolkit's ``plugin_call``, 300 s) could stay unanswered while the source
was resolved, the caller gave up and asked again, and the first request still created its job 16 minutes later: Sker
Ritual was downloaded twice, and a Deadly Quiet job appeared two minutes after the game had been uninstalled.

- A game that already has a job under way (not installed, not cancelled, not failed) gets that job back, not a second one.
- The same game asked again while its first request is still being resolved gets « already being prepared », not a
  second resolution.
- A job born from a request made before its game was uninstalled is cancelled at once, its files removed.
- ``options.respond_after`` (5 to 120 s, for callers that cannot wait): past that, the answer is « being prepared » and the
  request goes on by itself; its job shows in the downloads when it starts. The window of GameDeck does not pass it and
  waits as before.

The job under way was given back whatever edition was
asked — Frog Jump Online-Fix 1.3 got the FitGirl 1.0.1 job (ready, its Inno setup failed), Aground SteamRIP the GOG job
paused at 0 %, Placid Plastic Duck 2.2.0 the 2.0.1 transfer, Fortified's HTTP method its torrent — with ``ok: true``, as
if the new edition had started. A job of another release or another method is no longer given back: the answer says
which job holds the game, that nothing was started, and how to free it (cancel it, its files may be kept). The same
edition asked again still gets its job.

A request that never ended (its plugin call gone past 300 s, then no
job and no answer) kept every later request of the game at « being prepared » until GameDeck restarted. A request
older than ``STALE_S`` no longer holds the game: the next one is prepared.
"""
import asyncio
import re
import time

from ..core.i18n import tr
from ..core.torrent_shared import TERMINAL_STATES

STALE_S = 600   # A preparation older than this is taken as lost
_now = time.monotonic   # its own clock, so that a test can move it without stopping asyncio's

PREPARING = ('La demande d’installation de ce jeu est déjà en préparation ; sa tâche apparaîtra dans Téléchargements.',
             'This game’s install request is already being prepared; its job will show in Downloads.')
ALREADY = ('Ce jeu a déjà une tâche en cours dans Téléchargements.', 'This game already has a job under way in Downloads.')
REMOVED = ('Le jeu a été désinstallé pendant la demande : rien n’est téléchargé.',
           'The game was uninstalled during the request: nothing is downloaded.')


def _state(app):
    state = getattr(app, '_install_requests', None)
    if state is None:
        state = {'inflight': {}, 'removed': {}}
        try:
            app._install_requests = state
        except Exception:
            pass
    return state


def note_uninstalled(app, catalog_id):
    """Called when a game is uninstalled: a request made before is not to bring it back."""
    if catalog_id:
        _state(app)['removed'][str(catalog_id)] = time.monotonic()


def _active(app, catalog_id):
    pipe = getattr(app, 'torrent_pipeline', None)
    if pipe is None or not catalog_id:
        return None
    try:
        rows = pipe.store.load()
    except Exception:
        return None
    for job in rows or []:
        if (str(job.get('catalog_id') or '') == str(catalog_id) and job.get('status') not in TERMINAL_STATES
                and job.get('status') != 'error' and not job.get('update_mode')):
            return job
    return None


def active_job(app, catalog_id):
    """The id of a job of this game still under way, '' when there is none."""
    return str((_active(app, catalog_id) or {}).get('id') or '')


def _method(value):
    return re.sub(r'-rev-[0-9a-z]+$', '', str(value or '').strip())   # a method's revision changes with the catalogue


def _aliases(app, catalog_id, release_id):
    """The ids a release of this game answers to (its own and ``alias_source_ids``)."""
    try:
        entry = app.catalog.get(catalog_id) or {}
    except Exception:
        return set()
    for src in entry.get('sources') or []:
        ids = {str(src.get('id') or '')} | {str(a) for a in (src.get('alias_source_ids') or [])}
        if str(release_id) in ids:
            return ids
    return set()


def other_edition(job, source_id='', variant_id='', app=None):
    """True when ``job`` was made for another release or another method than the one asked now."""
    asked, held = _method(variant_id), _method(job.get('catalog_variant_id'))
    if asked and held:
        return asked != held
    have = str(job.get('catalog_source_id') or '')
    if not source_id or not have or str(source_id) == have:
        return False
    return str(source_id) not in _aliases(app, job.get('catalog_id'), have) if app is not None else True


def _conflict(job):
    what = ' '.join(x for x in (str(job.get('origin_source') or job.get('provider') or '').strip(), str(job.get('version') or '').strip()) if x) or str(job.get('title') or '')
    try:
        pct = f' · {float(job.get("progress") or 0):.0f} %'
    except (TypeError, ValueError):
        pct = ''
    state = f'{job.get("status") or ""}{pct}'
    return {'ok': False, 'edition_conflict': True, 'conflict_job_id': str(job.get('id') or ''),
            'error': tr(f'Ce jeu a déjà une tâche pour une autre édition ({what}, {state}) : rien n’a été lancé pour celle-ci. '
                        'Annuler cette tâche dans Téléchargements (ses fichiers peuvent être gardés), puis redemander cette édition.',
                        f'This game already has a job for another edition ({what}, {state}): nothing was started for this one. '
                        'Cancel that job in Downloads (its files can be kept), then ask for this edition again.')}


def _respond_after(options):
    try:
        value = float((options or {}).get('respond_after') or 0)
    except (TypeError, ValueError):
        return 0.0
    return min(120.0, value) if value >= 5 else 0.0


async def guarded(app, catalog_id, mapped_id, options, run, wanted=None):
    """Runs ``run()`` (the request itself) under the rules above; ``wanted`` is the (release id, method id) asked."""
    key = str(mapped_id or catalog_id or '')
    state = _state(app)
    existing = await asyncio.to_thread(_active, app, key)
    if existing:
        if wanted and await asyncio.to_thread(other_edition, existing, *wanted, app):
            return _conflict(existing)
        return {'ok': True, 'job_id': str(existing.get('id') or ''), 'already': True, 'message': tr(*ALREADY)}
    started = _now()
    since = state['inflight'].get(key)
    if since is not None and started - since < STALE_S:
        return {'ok': True, 'pending': True, 'message': tr(*PREPARING)}
    state['inflight'][key] = started

    async def whole():
        try:
            result = await run()
            if isinstance(result, dict) and result.get('ok') and result.get('job_id') and state['removed'].get(key, 0) > started:
                try:
                    await asyncio.to_thread(app.torrent_pipeline.cancel, result['job_id'], True)
                except Exception:
                    pass
                return {'ok': False, 'error': tr(*REMOVED), 'cancelled_job': result['job_id']}
            return result
        finally:
            if state['inflight'].get(key) == started:
                state['inflight'].pop(key, None)   # a newer request taken after this one went stale keeps its mark

    wait = _respond_after(options)
    if not wait:
        return await whole()
    task = asyncio.ensure_future(whole())
    try:
        return await asyncio.wait_for(asyncio.shield(task), wait)
    except asyncio.TimeoutError:
        return {'ok': True, 'pending': True, 'message': tr(*PREPARING)}


__all__ = ['active_job', 'guarded', 'note_uninstalled', 'other_edition']
