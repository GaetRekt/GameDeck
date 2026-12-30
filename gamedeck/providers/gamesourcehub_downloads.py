"""Optional unit-release bridge: bounded flights, no successful-response cache."""
import asyncio
from copy import copy, deepcopy
import time
from urllib.parse import urlencode
import re
from .gamesourcehub_download_contract import trusted_hint, project_release
from .gamesourcehub_download_origin import download_endpoint
from .gamesourcehub_download_http import StoreDownloadError, fetch_release
from .gamesourcehub_transport import _split_gsh_method_id
from ..core.runtime_metrics import count
from ..core.gsh_execution_context import valid_selection_context
from ..core.source_identity import known_identity, normalized_identity
from ..core.i18n import tr


def _state(provider):
    return provider.__dict__.setdefault('_gsh_unit_state', {'flights': {}, 'backoff': {}, 'unsupported': {}, 'used': False, 'stopping': False})


def invalidate_unit(provider):
    state = _state(provider)
    # Retry-After remains authoritative, including explicit user retries.
    # An explicit user retry may discover a newly upgraded old server.
    state['unsupported'].clear()
    return state['used']


async def unit_variants(provider, gid, source_hint=None):
    base_id, _ = _split_gsh_method_id(gid)
    hint = trusted_hint(provider, base_id, source_hint)
    if hint is None:
        hint = trusted_hint(provider, base_id, getattr(provider, '_index_rows_by_id', {}).get(base_id))
    if hint is None:return None  # Preserve non-GSH/custom/legacy providers.
    url = await asyncio.to_thread(download_endpoint, provider, hint['release_id'])
    if not url or '_fetch' in provider.__dict__ or '_fetch_url' in provider.__dict__:return None
    provider._gsh_verified_service_origin = url.split('/api/store-downloads/releases/')[0]
    context = hint.get('_gsh_list_context')
    if context is not None:
        if not valid_selection_context(context) or context.get('canonical_game_id') != hint['canonical_game_id'] or not isinstance(context.get('catalog_revision'),str) or re.fullmatch(r'[a-f0-9]{24}',context['catalog_revision']) is None:
            raise StoreDownloadError(tr('Contexte de sélection invalide ; actualiser les versions.', 'Invalid selection context; refresh the versions.'), retryable=False, refresh_required=True)
        if 'source_id' in context and (not known_identity(hint.get('source_identity')) or context.get('source_id') != hint['source_identity']['published_source_id']):
            raise StoreDownloadError(tr('Provenance de sélection invalide ; actualiser les versions.', 'Invalid selection origin; refresh the versions.'),'release_source_mismatch',retryable=False,refresh_required=True)
        url += '?'+urlencode(context)
    if (hint.get('source_identity') or {}).get('state') == 'conflict':
        raise StoreDownloadError(tr('Conflit de provenance de la version ; actualiser les versions.', 'Version origin conflict; refresh the versions.'),'source_identity_conflict',retryable=False,refresh_required=True)
    state = _state(provider)
    if state['stopping']:raise StoreDownloadError(tr('Le Catalogue est en cours d’arrêt.', 'The Catalog is shutting down.'))
    now = time.monotonic()
    if now < state['unsupported'].get(url.rsplit('/', 1)[0], 0):return None
    for key, (until, _) in list(state['backoff'].items()):
        if until <= now:state['backoff'].pop(key, None)
    if url in state['backoff']:raise StoreDownloadError(*state['backoff'][url][1])
    pin=normalized_identity(hint.get('source_identity'));scope=(pin['state'],pin['configured_origin'],pin['published_source_id'])
    key = (url, base_id, hint['canonical_game_id'], hint['origin_source'], hint.get('version'), hint['title'],scope)
    task = state['flights'].get(key)
    if task is None:
        if len(state['flights']) >= 4:raise StoreDownloadError(tr('Trop de préparations en cours ; réessayer dans quelques secondes.', 'Too many preparations in progress; try again in a few seconds.'))
        async def load():
            document = await asyncio.to_thread(fetch_release, url)
            if document is None and context is not None:raise StoreDownloadError(tr('Contrat de sélection indisponible ; actualiser les versions.', 'Selection contract unavailable; refresh the versions.'), retryable=False, refresh_required=True)
            if document is None:
                state['unsupported'][url.rsplit('/', 1)[0]] = time.monotonic() + 300
                count('downloads.unit.legacy_fallback')
                return None
            owner=copy(provider);owner._gsh_verified_service_origin=url.split('/api/store-downloads/releases/')[0]
            methods = await asyncio.to_thread(project_release, owner, hint, document)
            if context:
                for method in methods:method['_gsh_list_context'] = dict(context)
            state['used'] = True
            # Only a configured origin supplies this endpoint; no response URL overrides it.
            provider._gsh_unit_resolver_url = url.split('/api/store-downloads/')[0] + '/api/download-resolver/resolve'
            count('downloads.unit.success')
            return methods
        task = asyncio.create_task(load(), name='gamedeck-unit-release')
        state['flights'][key] = task
        def settled(done):
            if state['flights'].get(key) is done:state['flights'].pop(key, None)
            if done.cancelled():return
            exc = done.exception()
            if isinstance(exc, StoreDownloadError) and exc.retry_after:
                if len(state['backoff']) >= 32:state['backoff'].pop(next(iter(state['backoff'])))
                state['backoff'][url] = (time.monotonic() + exc.retry_after, (str(exc), exc.code, exc.retry_after))
        task.add_done_callback(settled)
    else:count('downloads.unit.coalesced')
    return deepcopy(await asyncio.shield(task))


async def unit_resolve(provider, gid, source_hint=None):
    rows = await unit_variants(provider, gid, source_hint)
    if rows is None:return False, None
    _, method = _split_gsh_method_id(gid)
    return True, next((r for r in rows if r.get('variant_id') == method), None) if method else (rows[0] if rows else None)


def stop_unit_lookups(providers):
    from .gsh_http_lifecycle import stop_resolver
    active = 0
    for provider in providers:
        active += stop_resolver(provider)
        state = provider.__dict__.get('_gsh_unit_state')
        if state:
            state['stopping'] = True
            for task in list(state['flights'].values()):task.cancel()
    return active


async def resolve_catalog_source(provider, gid, entry):
    """Reuse the exact persisted identity in diagnostics, without warming all releases."""
    from .manifest import ManifestProvider
    if not isinstance(provider, ManifestProvider):return await provider.resolve(gid)
    from .verification_source_identity import persisted_source_identity
    resolved_id, hint = persisted_source_identity(provider, gid, entry)
    return await provider.resolve(resolved_id, source_hint=hint)
