"""Direct downloads taken up again after GameDeck reloads.

A hoster's temporary link is never written to disk. After a reload of GameDeck (an update installed during a download),
such a job came back as an error, « Lien direct temporaire non persisté — relance le téléchargement depuis la fiche du
jeu » (Risk of Rain 2 at 57 %, Sons of the Forest at 0.3 %). Asking the same install again from the game's sheet — same
catalogue entry, same source, same method — resolved the link afresh and the same job went on from its files (58 %).

That same request is made here for each such job, once, without the player: same entry, source, method, folder and
« download only » choice. Never another method (no fallback to the next way), never an update job (its target folder
and version checks belong to the update window), and never a job the player cancelled or held. A request that fails
leaves the job as it was, with the answer in the log.
"""
import asyncio

from ..core.torrent_direct_hold import LOST
from ..core.i18n import tr


# Three MegaDB jobs being resolved while GameDeck was updated ended on « the
# download did not start (console browser unavailable) », and « Reprendre » answered « not paused ». A hoster's page that
# could not be opened because the console's browser went away with the reload is asked again at the next start, once;
# one whose page opened but did not start is asked again when the player resumes it.
BROWSER_GONE = ('navigateur de la console indisponible', 'console browser unavailable')
PAGE_NOT_STARTED = BROWSER_GONE + ('le téléchargement n’a pas démarré', 'the download did not start', 'aucun téléchargement n’a démarré',
                                   'no download started')


def _said(job, marks):
    text = str(job.get('error') or '').casefold()
    return any(mark in text for mark in marks)


def lost_after_reload(jobs):
    """Direct jobs that only lost their temporary link to a reload and can be asked again as they were."""
    return [job for job in jobs or () if isinstance(job, dict) and job.get('type') == 'direct'
            and job.get('status') == 'error'
            and (((job.get('error') == LOST or job.get('link_expired')) and job.get('direct_resume_requires_source'))
                 or (_said(job, BROWSER_GONE) and not job.get('link_asked_again')))
            and not job.get('update_mode') and job.get('catalog_id') and job.get('source_id')]


def request_for(job):
    """The install request the game's sheet would send for this job's entry, source and method."""
    # The method's full identifier as the sheet sent it (« source::method »). For a multipart download the job's
    # ``source_id`` is the resolved unit's shorter one, which the provider answers « inconnue ou périmée » (Sons of the
    # Forest, a console); jobs written formerly only have that one.
    options = {'variant_id': str(job.get('catalog_variant_id') or job['source_id'])}
    if job.get('install_root'):
        options['install_root'] = str(job['install_root'])
    if job.get('auto_install_requested') is False:
        options['download_only'] = True
    return str(job['catalog_id']), str(job.get('catalog_provider') or ''), str(job.get('catalog_source_id') or ''), options


def later(answer):
    """A refusal that a later request can pass. GameSourceHub rebuilds its store after each publication of the
    catalogue (a few minutes of « 503 index_preparing »), and during it a method's identifier is answered « inconnue ou
    périmée » (Sons of the Forest, for four minutes)."""
    text = str(answer.get('error') or '').casefold()
    return bool(answer.get('retryable') or answer.get('code') in {'index_preparing', 'index_unavailable'}
                or 'prépare' in text or 'périmée' in text or 'momentanément' in text
                or 'preparing' in text or 'out of date' in text or 'for the moment' in text)


async def resume_lost_direct_jobs(app):
    pipeline = getattr(app, 'torrent_pipeline', None)
    if pipeline is None:
        return {'ok': False, 'resumed': [], 'error': tr('Le Catalogue démarre encore', 'The Catalog is still starting')}
    jobs = await asyncio.to_thread(pipeline.store.load)
    resumed = []
    for job in lost_after_reload(jobs):
        if _said(job, BROWSER_GONE):   # Once only — a second failure stays for the player's « Reprendre »
            await asyncio.to_thread(pipeline._patch, job.get('id'), link_asked_again=True)
        catalog_id, provider, source_id, options = request_for(job)
        try:
            answer = await app.install_catalog(catalog_id, provider, source_id, options)
        except Exception as exc:  # noqa: BLE001 — one job's failure never stops the others
            answer = {'ok': False, 'error': f'{type(exc).__name__}'}
        answer = answer if isinstance(answer, dict) else {}
        row = {'job_id': job.get('id'), 'ok': bool(answer.get('ok')), 'same_job': answer.get('job_id') == job.get('id')}
        if not row['ok']:
            row['error'] = str(answer.get('error') or '')[:200]
            row['later'] = later(answer)
        resumed.append(row)
        logs = getattr(app, 'logs', None)
        if logs:
            await asyncio.to_thread(logs.add, 'info' if row['ok'] else 'warning',
                                    f"reprise après rechargement : {job.get('title') or job.get('id')} → "
                                    + ('repris' if row['ok'] else row.get('error', 'refusé')))
    return {'ok': True, 'resumed': resumed, 'retry': any(row.get('later') for row in resumed)}


async def ask_again(app, job):
    """The same entry and method asked once for a job whose link expired; True when the same job
    goes on. The job is marked first, so a second failure goes to the next way to download."""
    pipeline = getattr(app, 'torrent_pipeline', None)
    if pipeline is None or not lost_after_reload([job]):
        return False
    await asyncio.to_thread(pipeline._patch, job.get('id'), link_asked_again=True)
    catalog_id, provider, source_id, options = request_for(job)
    try:
        answer = await app.install_catalog(catalog_id, provider, source_id, options)
    except Exception as exc:  # noqa: BLE001
        answer = {'ok': False, 'error': type(exc).__name__}
    answer = answer if isinstance(answer, dict) else {}
    same = bool(answer.get('ok')) and answer.get('job_id') == job.get('id')
    logs = getattr(app, 'logs', None)
    if logs:
        await asyncio.to_thread(logs.add, 'info' if same else 'warning', f"lien expiré : {job.get('title') or job.get('id')} → "
                                + ('repris sur ses fichiers' if same else str(answer.get('error') or 'non repris')[:200]))
    if not same and job.get('link_expired'):
        # The line kept saying « GameDeck le redemande »
        # after the one request had failed. It now says the request failed, why, and that « Reprendre » asks again.
        why = str(answer.get('error') or '').strip()[:120] or tr('pas de réponse', 'no answer')
        status = job.get('http_status') or 403
        await asyncio.to_thread(pipeline._patch, job.get('id'), error=tr(ASKED_FAILED, ASKED_FAILED_EN).format(status=status, why=why))
    return same


ASKED_FAILED = ('Lien de l’hébergeur expiré (HTTP {status}) ; GameDeck l’a redemandé sans succès ({why}). « Reprendre » le '
                'redemande, et le téléchargement reprendra où il en était.')
ASKED_FAILED_EN = ('Host link expired (HTTP {status}); GameDeck asked for it again without success ({why}). « Resume » asks '
                   'again, and the download will go on where it was.')
NOT_RENEWED = ('Le lien n’a pas pu être redemandé à la source ; réessayer dans un moment, ou relancer depuis la fiche du jeu.')
NOT_RENEWED_EN = ('The link could not be asked again from the source; try again in a moment, or start again from the game page.')


async def resume_or_ask_again(app, job_id, resume):
    """« Reprendre » on a direct download held before GameDeck reloaded (The Spell Brigade, a console): its hoster's temporary link is never written to disk, so the resume ended on « Lien direct temporaire non
    persisté ». The same entry and method are then asked once, and the same job goes on from its files."""
    answer = await resume()
    if not isinstance(answer, dict) or answer.get('ok') or app is None:
        return answer
    job = await asyncio.to_thread(app.torrent_pipeline.get, job_id, False) or {}
    if answer.get('error') == LOST:
        if job.get('link_asked_again') or not await ask_again(app, job):
            return answer
        return {'ok': True, 'direct': True, 'asked_again': True}
    # A link that expired during the download, which
    # GameDeck's one request could not renew, stayed « en erreur » and « Reprendre » answered « not paused ». The player
    # asking is a new request: the same entry and method are asked again, and the same job goes on from its files.
    # The reload of GameDeck recomputes ``direct_resume_requires_source`` from the
    # parts kept on disk, and a hoster's plain address (pixeldrain) needs no source — the flag went back to False and this
    # branch was never reached. The expired link is enough; the request is the player's.
    if (job.get('link_expired') or job.get('hoster_quota') or _said(job, PAGE_NOT_STARTED)) and job.get('status') == 'error' and job.get('type') == 'direct':
        # A hoster's quota (core/hoster_quota) is asked again the same way once the player resumes
        if await ask_again(app, {**job, 'direct_resume_requires_source': True, 'link_expired': True}):
            return {'ok': True, 'direct': True, 'asked_again': True}
        return {'ok': False, 'error': tr(NOT_RENEWED, NOT_RENEWED_EN)}
    return answer
