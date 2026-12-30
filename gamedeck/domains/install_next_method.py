"""When the way chosen to download a release gives nothing, the next one is tried by itself.

Seen on a console: Duck Game's first direct link answered
HTTP 403, the transfer stopped on that error, and the window had to be opened again to pick another way by hand.

Only a transfer that received nothing is replaced, and only by a way that needs nobody: a direct link GameSourceHub
already holds, or a torrent. The ways are taken in the order the window lists them, within the same release, three
changes at most for one request. A way that opens a page, asks for a telephone or waits for an answer is never
started by GameDeck alone; an update or a repair is never replaced. The transfer that follows says which way failed
and which was taken (`method_note`), and the failed one leaves the list.

A torrent fails nothing when it has no source: it waits. After a quarter of an hour of qBittorrent trying without a
byte nor a seed (`core/torrent_silent`), it is replaced the same way — and only once another way has really started:
when none can be taken alone, the torrent is left waiting, as it always was.
"""
import asyncio

from ..core.redaction import redact_text
from ..core.torrent_silent import SILENT_AFTER, silent
from ..core.transfer_superseded import MAX_SEEN, nothing_arrived   # (shared with the lines a finished install leaves without an object)
from ..core.i18n import tr

MAX_CHANGES = 3
NOBODY_NEEDED = ('http', 'torrent')
NEVER_REPLACED = ('selection_rejected', 'package_requires_existing_game', 'already_installed')


def label(variant):
    """« Direct · HTTP · pixeldrain.com »: what the window calls the way, with its host when it has one."""
    variant = variant if isinstance(variant, dict) else {}
    name = str(variant.get('method_label') or variant.get('kind') or tr('méthode', 'method')).split(' · résolu')[0].split(' · resolved')[0].strip()[:80]
    hosts = [str(host)[:60] for host in variant.get('method_hosts') or [] if isinstance(host, str) and host.strip()] if isinstance(variant.get('method_hosts'), list) else []
    return f'{name} · {hosts[0]}' if hosts and hosts[0].casefold() not in name.casefold() else name


def takes_nobody(variant):
    """A way GameDeck can start alone: a direct link that is ready, or a torrent."""
    if not isinstance(variant, dict) or not str(variant.get('id') or '').strip():
        return False
    kind = str(variant.get('kind') or '')
    if kind not in NOBODY_NEEDED or variant.get('requires_existing_game') is True or variant.get('requires_base_game') is True:
        return False
    return kind != 'http' or str(variant.get('download_readiness') or 'ready') == 'ready'


def content(variant):
    """What the way brings: the whole game, an update, a hotfix… Read on the console: the fourth
    way listed for Duck Game is a hotfix, beside three that are the full game."""
    return (str(variant.get('content_kind') or 'full'), str(variant.get('package_type') or 'full_game'))


def following(variants, failed_id, tried=()):
    """The ways to try after the one that failed: those listed after it, then those listed before — never one already
    tried, never one that brings something else than the failed one did."""
    rows = [row for row in variants or [] if isinstance(row, dict)]
    place = next((index for index, row in enumerate(rows) if str(row.get('id') or '') == str(failed_id)), None)
    if place is None:
        return []
    done = {str(value) for value in tried} | {str(failed_id)}
    same = content(rows[place])
    return [row for row in rows[place + 1:] + rows[:place] if takes_nobody(row) and str(row.get('id')) not in done and content(row) == same]


def before(job):
    """The ways already tried before this transfer's own. A transfer started by a change carries its own way at the end
    of `method_tried`: counted there, each change used two of the three allowed (in the code:
    the third way was never followed by a fourth)."""
    tried = [str(value) for value in job.get('method_tried') if value] if isinstance(job.get('method_tried'), list) else []
    return tried[:-1] if tried and tried[-1] == str(job.get('source_id') or '') else tried


def gave_nothing(pipe, job):
    """A first install that received nothing: a direct link stopped on an error, or a torrent left without a source."""
    if not isinstance(job, dict) or job.get('type') not in ('direct', 'torrent'):
        return False
    if job.get('operation') != 'install' or job.get('update_mode') or job.get('repair_mode') or job.get('adopted_external_update'):
        return False
    if not all(isinstance(job.get(key), str) and job.get(key) for key in ('catalog_id', 'catalog_provider', 'catalog_source_id', 'source_id')):
        return False
    if job.get('type') == 'torrent':
        return silent(job)
    return job.get('status') == 'error' and nothing_arrived(pipe, job)


def replaceable(pipe, job):
    """It gave nothing, and was not already replaced thrice."""
    return gave_nothing(pipe, job) and len(before(job)) < MAX_CHANGES


def why(text):
    """The failure in a few words for the note: « HTTP 403 », else the start of the error."""
    import re
    text = redact_text(str(text or '')).strip()
    status = re.search(r'\bHTTP(?: Error)?\s*(\d{3})\b', text, re.I)
    return f'HTTP {status.group(1)}' if status else (text[:70].rstrip() or tr('échec', 'failed'))


async def _variants(app, catalog_id, provider, source_id):
    choices = await app.catalog_release_choices(catalog_id)
    row = next((item for item in (choices or {}).get('items') or [] if isinstance(item, dict)
                and str(item.get('provider') or '') == provider and str(item.get('id') or '') == source_id), None)
    if not row:
        return []
    listed = await app.providers.variants_detailed(provider, source_id, row, False)
    rows = listed if isinstance(listed, list) else (listed or {}).get('items') if isinstance(listed, dict) else []
    return [item for item in rows or [] if isinstance(item, dict)]


async def take_next(app, catalog_id, provider, source_id, options, tried, reason, replaced='', waiting=''):
    """Starts the first following way that accepts to start. Returns its result with `method_note`, or None. An answer
    that only points back at the transfer being replaced (`replaced`) is not a start. `waiting` is the torrent left
    without a source that this chain of replacements began with: it is kept on the new transfer (`back_to_torrent`)."""
    tried = [str(value) for value in tried if value][-(MAX_CHANGES + 1):]
    left = MAX_CHANGES - (len(tried) - 1)
    if left <= 0 or not tried:
        return None
    variants = await _variants(app, catalog_id, provider, source_id)
    failed = next((row for row in variants if str(row.get('id') or '') == tried[-1]), None)
    if failed is None or not takes_nobody(failed):
        return None     # the way that failed needed the player: what follows is theirs to choose
    for variant in following(variants, tried[-1], tried)[:left]:
        tried.append(str(variant['id']))
        result = await app.install_catalog(catalog_id, provider, source_id, {**options, 'variant_id': str(variant['id'])})
        if not isinstance(result, dict) or not result.get('ok') or (replaced and str(result.get('job_id') or '') == replaced):
            continue
        if await asyncio.to_thread(not_started, app, result):
            continue
        note = tr(f'« {label(failed)} » n’a rien donné ({why(reason)}) : le Catalogue a pris « {label(variant)} ».', f'“{label(failed)}” gave nothing ({why(reason)}): the Catalog took “{label(variant)}”.')
        new_id = str(result.get('job_id') or '')
        if new_id:
            await asyncio.to_thread(app.torrent_pipeline._patch, new_id, method_tried=list(tried), method_note=note, **({'method_waiting': waiting} if waiting else {}))
        await asyncio.to_thread(app.logs.add, 'warning', f'install: {catalog_id} · {note}')
        return {**result, 'method_note': note, 'method_changed': True}
    return None


def not_started(app, result):
    """An answer « ok » whose transfer is not on the list, or already cancelled or failed,
    started nothing — The Long Drive showed two lines « Remplacé par la méthode suivante » and no following transfer.
    Such an answer is not a replacement: the next way is tried, or the line says there is none left."""
    jid = str(result.get('job_id') or '') if isinstance(result, dict) else ''
    if not jid:
        return False            # an answer without a transfer of its own (a launcher, a page) is taken as it is
    try:
        row = app.torrent_pipeline.get(jid, False)
    except Exception:
        return False
    return not isinstance(row, dict) or not row or row.get('status') in ('cancelled', 'error')


NONE_LEFT = 'Aucune autre méthode à essayer seul : en choisir une autre dans la fiche du jeu.'
BACK = 'Les autres méthodes n’ont rien donné : GameDeck a repris le torrent, qui attend une source.'
NONE_LEFT_EN = 'No other method to try by itself: choose another one on the game page.'
BACK_EN = 'The other methods gave nothing: GameDeck took the torrent back, which waits for a source.'


async def back_to_torrent(app, job, jid, options, waiting, tried):
    """The ways taken in place of a torrent left without a source gave nothing either: that torrent is asked again and
    left waiting, as it would have been — replacing it must never leave less than not replacing it. It is not told
    silent a second time (`method_asked_at`)."""
    result = await app.install_catalog(job['catalog_id'], job['catalog_provider'], job['catalog_source_id'], {**options, 'variant_id': waiting})
    new_id = str(result.get('job_id') or '') if isinstance(result, dict) and result.get('ok') else ''
    if not new_id or new_id == jid or await asyncio.to_thread(not_started, app, result):
        return None
    import time
    await asyncio.to_thread(app.torrent_pipeline._patch, new_id, method_tried=list(tried), method_note=tr(BACK, BACK_EN), method_asked_at=int(time.time()))
    await asyncio.to_thread(app.logs.add, 'warning', f"install: {job['catalog_id']} · {BACK}")
    return {**result, 'method_note': tr(BACK, BACK_EN), 'method_changed': True}


async def after_failed_job(app, jid):
    """Called when a direct transfer ended on an error: replaces it when it may be, and takes it off the list."""
    try:
        pipe = app.torrent_pipeline
        job = await asyncio.to_thread(pipe.get, jid, False) or {}
        from .direct_resume_after_reload import ask_again        # An expired link, the same way first
        if job.get('link_expired') and not job.get('link_asked_again') and await ask_again(app, job):
            return None
        may = await asyncio.to_thread(replaceable, pipe, job)
        if not may and not (job.get('method_waiting') and job.get('type') == 'direct' and await asyncio.to_thread(gave_nothing, pipe, job)):
            return None     # (the last of three changes that gives nothing still gives the torrent it replaced back)
        await asyncio.to_thread(app.logs.add, 'info', f"install: {job['catalog_id']} · rien reçu par « {jid[:8]} » : méthode suivante cherchée")
        tried = [*before(job), job['source_id']]
        options = {'download_only': job.get('auto_install_requested') is not True}
        if job.get('install_root'):
            options['install_root'] = str(job.get('install_root'))
        torrent = job.get('type') == 'torrent'
        reason = job.get('error') or (tr(f'aucune source en {SILENT_AFTER // 60} min', f'no source in {SILENT_AFTER // 60} min') if torrent else '')
        waiting = job['source_id'] if torrent else str(job.get('method_waiting') or '')
        taken = await take_next(app, job['catalog_id'], job['catalog_provider'], job['catalog_source_id'], options, tried, reason, jid, waiting) if may else None
        if not taken and waiting and not torrent:
            taken = await back_to_torrent(app, job, jid, options, waiting, tried)
        if taken and str(taken.get('job_id') or '') not in ('', jid):
            await asyncio.to_thread(pipe.cancel, jid, True)
            # The line said « Annulé » with no error, as if the player had cancelled it.
            await asyncio.to_thread(pipe._patch, jid, replaced_by=str(taken['job_id']), replaced_reason=why(reason),
                                    install_message=tr(f'Remplacé par la méthode suivante · {why(reason)}', f'Replaced by the next method · {why(reason)}'))
        if not taken:
            await asyncio.to_thread(app.logs.add, 'info', f"install: {job['catalog_id']} · aucune autre méthode à prendre seul")
            if not torrent:
                await asyncio.to_thread(pipe._patch, jid, methods_exhausted=True, install_message=tr(NONE_LEFT, NONE_LEFT_EN))
                await none_left(app, job, tried, reason)
            if torrent:
                # The line said nothing of it — Borderlands 3 waited two hours and a half on « Progression non
                # fournie » although GameDeck knew no source had come. The line tells it while
                # nothing has arrived (`sources_alone`); what it says lives in the frontend.
                await asyncio.to_thread(pipe._patch, jid, sources_alone=True)
        return taken
    except Exception as ex:
        try:
            await asyncio.to_thread(app.logs.add, 'warning', f'install: méthode suivante non essayée : {redact_text(ex)}')
        except Exception:
            pass
        return None


async def none_left(app, job, tried, reason):
    """Every way of the release that brings the whole game was tried and gave no file — none is left for the player
    to choose either: the release is no longer offered for a while (release_artifacts). A way still untried (a page, a
    telephone) keeps it offered."""
    try:
        ways = await _variants(app, job['catalog_id'], job['catalog_provider'], job['catalog_source_id'])
    except Exception:
        return False
    tried = [str(value) for value in tried if value]
    left = MAX_CHANGES - (len(tried) - 1)
    done = set(tried) | ({str(row['id']) for row in following(ways, tried[-1], tried)[:left]} if tried and left > 0 else set())  # what take_next asked
    if not ways or any(content(way) == ('full', 'full_game') and str(way.get('id') or '') not in done for way in ways):
        return False
    from .release_artifacts import remember_none
    return await asyncio.to_thread(remember_none, app, job['catalog_provider'], job['catalog_source_id'], why(reason))


def keep_loop(app):
    """Keeps the loop of the request being served: the one the next way is asked on. Called by the install request and
    by the reading of the transfers, which is what notices a torrent left without a source."""
    pipe = getattr(app, 'torrent_pipeline', None)
    if pipe is not None:
        pipe.method_loop = asyncio.get_running_loop()
    return pipe


def arm(app):
    """From a running loop: lets the transfers' own threads ask for the next way. The loop kept is the one of the
    latest request — the one the plugin started in may be closed by the time a transfer fails (the failure was then told to a loop that no longer ran, and nothing followed)."""
    pipe = keep_loop(app)
    if pipe is None:
        return False
    if callable(getattr(pipe, 'method_failed_cb', None)):
        return False

    def failed(jid):
        loop = getattr(pipe, 'method_loop', None)
        if loop is None or loop.is_closed() or not loop.is_running():
            app.logs.add('warning', 'install: méthode suivante non essayée : aucune boucle active pour la demander')
            return
        asyncio.run_coroutine_threadsafe(after_failed_job(app, str(jid)), loop)
    pipe.method_failed_cb = failed
    return True


async def chosen_alone(app, catalog_id, provider, source_id):
    """A release asked without a way (the window always chooses one; a request from elsewhere may not): the first way
    listed that brings the whole game and needs nobody. Read on a console: left to itself,
    such a request took the release's first way, one that waits for a telephone, and answered after two minutes.
    '' when the release lists no such way, or cannot be read: the request then goes on as it always did."""
    try:
        rows = await _variants(app, catalog_id, provider, source_id)
    except Exception:
        return ''
    row = next((row for row in rows if takes_nobody(row) and content(row) == ('full', 'full_game')), None)
    if row is None:
        return ''
    await asyncio.to_thread(app.logs.add, 'info', f'install: {catalog_id} · aucune méthode choisie : GameDeck prend « {label(row)} »')
    return str(row['id'])


async def install_catalog_or_next(app, catalog_id, provider='', source_id='', options=None):
    """The install asked from the window; when the chosen way refuses to start, the next one is taken. Never a
    second job for a game under way, nor a second resolution of the same request, nor a job after its game was removed
    (install_request_guard)."""
    options = options if isinstance(options, dict) else {}
    from .install_request_guard import guarded
    mapped, asked = catalog_id, source_id
    try:
        from ..core.catalog_source_holder import entry_for_request
        entry, mapped, _, asked = await asyncio.to_thread(entry_for_request, app.catalog, catalog_id, provider, source_id)
        mapped, asked = (mapped, asked or source_id) if entry else (catalog_id, source_id)
    except Exception:
        mapped, asked = catalog_id, source_id
    return await guarded(app, catalog_id, mapped, options,
                         lambda: _install_catalog_or_next(app, catalog_id, provider, source_id,
                                                          {k: v for k, v in options.items() if k != 'respond_after'}),
                         wanted=(str(asked or ''), str(options.get('variant_id') or '')))   # Another edition is not this job


async def _install_catalog_or_next(app, catalog_id, provider, source_id, options):
    try:
        arm(app)
    except Exception:
        pass
    if not str(options.get('variant_id') or '').strip() and provider and source_id:
        alone = await chosen_alone(app, catalog_id, str(provider), str(source_id))
        if alone:
            options = {**options, 'variant_id': alone}
    result = await app.install_catalog(catalog_id, provider, source_id, options)
    chosen = str(options.get('variant_id') or '')
    if not isinstance(result, dict) or result.get('ok') or not chosen or not provider or not source_id or any(result.get(flag) for flag in NEVER_REPLACED):
        return result
    try:
        taken = await take_next(app, catalog_id, provider, source_id, options, [chosen], result.get('error'))
    except Exception as ex:
        await asyncio.to_thread(app.logs.add, 'warning', f'install: méthode suivante non essayée : {redact_text(ex)}')
        taken = None
    return taken or result
