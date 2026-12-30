"""A direct download whose link came from a hoster page asks that page again when it has to start over.

Measured on a console: a plugin restart cut a 1fichier download at 28 MB; its link was not kept (by
design, a hoster link is never written to disk), the transfer ended in error, and the hoster then imposed 230 minutes
before another free download. The public page is kept instead. The transfer resumes by itself: it asks the page for a
new link, and when the hoster announces a delay it waits for it, says until when, and goes on.
"""
import asyncio
import time

from .torrent_direct_state import hoster_page, runtime_direct_headers, validate_direct_url
from .i18n import tr

MAX_WAIT, MAX_ROUNDS, MARGIN = 6 * 3600, 4, 60


async def hoster_part(pipe, jid, part, idx, total, token, clock=time.time, sleep=asyncio.sleep):
    """The part with a fresh link from its hoster page; None when the transfer was cancelled meanwhile."""
    from .direct_hoster import HosterResolutionError, resolve_known_hoster_item
    from .direct_hoster_more import told
    from .torrent_direct_retry import cancelled as cancel_begun
    page = hoster_page(part)
    if not page:
        raise RuntimeError(tr('page de l’hébergeur non reconnue : relancer le téléchargement depuis la fiche du jeu', 'host page not recognised: start the download again from the game page'))
    label = f'volume {idx + 1}/{total}'
    resume = part.get('_hoster_resume') if callable(part.get('_hoster_resume')) else None

    def cancelled():
        return cancel_begun(pipe, jid)

    for _ in range(MAX_ROUNDS):
        # A cancelled transfer is never revived: measured on a console, its cut download was taken for an
        # expired link, the page was asked again and the line went back to « downloading » after « Annulé ».
        if cancelled():
            return None
        pipe._patch(jid, status='downloading', state=tr(f'{label} · lien de l’hébergeur', f'{label} · host link'), hoster_retry_at=0, last_progress_at=int(clock()),
                    install_message=tr('Lien demandé à l’hébergeur · il peut imposer une attente', 'Link asked of the host · it may impose a wait'))
        going_on, resume = resume, None  # The visit begun by « Installer » is continued once; after that the page is asked afresh.

        def ask(going_on=going_on):
            def waits(seconds):  # The wait the page imposes on every visitor (1fichier: a minute), shown while it runs.
                if not cancelled():
                    pipe._patch(jid, state=tr(f'{label} · attente imposée par l’hébergeur', f'{label} · wait imposed by the host'), hoster_retry_at=int(clock() + seconds),
                                install_message=tr(f'Attente de {seconds} s imposée par l’hébergeur · le téléchargement démarre ensuite', f'{seconds} s wait imposed by the host · the download starts afterwards'))
            with told(waits):
                if going_on is None:
                    return resolve_known_hoster_item({'parts': [{'url': page, 'filename': part.get('filename') or ''}]})
                try:
                    return {'parts': going_on()}
                except RuntimeError as exc:
                    error = HosterResolutionError(str(exc))
                    error.retry_after = int(getattr(exc, 'retry_after', 0) or 0)
                    raise error from exc
        try:
            item = await asyncio.to_thread(ask)
        except HosterResolutionError as exc:
            wait = min(int(getattr(exc, 'retry_after', 0) or 0), MAX_WAIT)
            if wait <= 0 and going_on is not None:
                continue  # The continued visit gave nothing (it may have grown old in the queue): the page is asked afresh.
            if wait <= 0:
                raise RuntimeError(str(exc)) from None
            if cancelled():
                return None  # Cancelled while the page answered with a delay: the line stays « Annulé ».
            until = clock() + wait + MARGIN
            pipe._patch(jid, state=tr(f'{label} · attente imposée par l’hébergeur', f'{label} · wait imposed by the host'), hoster_retry_at=int(until),
                        install_message=f'{exc}'+tr(' · reprise automatique vers ', ' · resumes automatically at ')+time.strftime('%H:%M', time.localtime(until)))
            while clock() < until:
                if pipe.installer.downloads.shutdown_requested(token):
                    raise RuntimeError('runtime arrêté')
                if cancelled():
                    return None
                pipe._patch(jid, last_progress_at=int(clock()))  # Waiting on the hoster is not a stalled transfer.
                await sleep(min(20, max(1, until - clock())))
            continue
        if cancelled():
            return None  # Cancelled while the page was being asked: the link is not used.
        rows = [row for row in item.get('parts') or [] if isinstance(row, dict)]
        wanted = str(part.get('filename') or '').casefold()
        row = next((row for row in rows if str(row.get('filename') or '').casefold() == wanted), rows[0] if len(rows) == 1 else None)
        url = validate_direct_url(row.get('url')) if row else ''
        if not url:
            raise RuntimeError(tr('l’hébergeur ne propose plus ce fichier', 'the host no longer offers this file'))
        fresh = {**part, 'url': url, 'mirrors': [], '_ephemeral_resolution': True, '_hoster_page': page}
        fresh.pop('_hoster_resume', None)
        headers = runtime_direct_headers({'_trusted_hoster_resolution': True}, row)
        if headers:
            fresh['_headers'] = headers
            if row.get('_aria2c_ready') is True:
                fresh['_aria2c_ready'] = True
        pipe._patch(jid, hoster_retry_at=0)
        return fresh
    raise RuntimeError(tr('l’hébergeur impose encore une attente : relancer le téléchargement plus tard depuis la fiche du jeu', 'the host still imposes a wait: start the download again later from the game page'))
