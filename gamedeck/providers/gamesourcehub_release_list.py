"""Fresh, bounded per-game release summaries from a configured GSH source."""
import time
import re
from urllib.parse import quote, urlencode
from .gamesourcehub_download_http import StoreDownloadError, fetch_release
from .gamesourcehub_download_origin import download_endpoint
from .gamesourcehub_row import build_gsh_row
from .gamesourcehub_download_facts import preserve_release_facts
from ..core.runtime_metrics import count, span
from ..core.gsh_execution_context import scope_supported
from .gsh_execution_selection import require_pc_release
from ..core.source_identity import identity_fields, known_identity
from ..core.i18n import tr

MAX_PAGES = 8
PAGE_SIZE = 60


def _fail():
    return StoreDownloadError(tr('Liste de versions incohérente ; actualiser le catalogue et le choix.', 'Inconsistent version list; refresh the catalogue and the choice.'),
                              'gsh-release-list-identity', retryable=False, refresh_required=True)


def _text(value, limit=256):
    return isinstance(value, str) and bool(value) and len(value) <= limit and not any(ord(c) < 32 or ord(c) == 127 for c in value)


def _read_release_list(provider, entry, stored, verified_capabilities=None):
    from .manifest import ManifestProvider
    if not isinstance(provider, ManifestProvider) or any(k in provider.__dict__ for k in ('_fetch','_fetch_url')):return None
    hints = [s for s in stored if s.get('provider') == provider.id]
    if not hints or any(s.get('manifest_schema') != 'gamesourcehub-index-v1' or s.get('identity_ambiguous') for s in hints):return None
    ids = {s.get('canonical_game_id') for s in hints}
    if len(ids) != 1:return None
    canonical = next(iter(ids))
    if not _text(canonical):return None
    endpoint = download_endpoint(provider, '_')
    if '/api/store-downloads/releases/' not in endpoint:return None
    root = endpoint.split('/api/store-downloads/releases/')[0]
    provider._gsh_verified_service_origin = root
    if verified_capabilities is None:
        capabilities = fetch_release(root+'/api/discovery/capabilities', operation='downloads.release_caps')
    else:
        if not isinstance(verified_capabilities,tuple) or len(verified_capabilities)!=2 or verified_capabilities[0]!=root:raise _fail()
        capabilities=verified_capabilities[1]  # owned fresh read, scoped to this one backend transaction
    if capabilities is None:return None
    if not isinstance(capabilities,dict):raise _fail()
    if capabilities.get('releaseListContractVersion') != 1:return None
    provider._gsh_source_identity_contract = capabilities.get('sourceIdentityContractVersion')
    parameters = capabilities.get('releaseUnitContextParameters')
    source_context = isinstance(parameters,list) and 'source_id' in parameters
    pc_scope=scope_supported(capabilities)
    offset, revision, result, seen, total = 0, '', [], set(), None
    started = time.monotonic()
    for _ in range(MAX_PAGES):
        if time.monotonic()-started > 20:raise StoreDownloadError(tr('La liste des versions a dépassé son délai ; réessayer.', 'The version list timed out; try again.'))
        params = {'limit':PAGE_SIZE,'offset':offset}
        if pc_scope:params['client_domain']='gamedeck'
        if revision:params['catalog_revision'] = revision
        url = root+'/api/discovery/games/'+quote(canonical, safe='')+'/releases?'+urlencode(params)
        with span('downloads.release_list', memory=True):
            doc = fetch_release(url, operation='downloads.release_list')
        if not isinstance(doc, dict):raise _fail()
        association = doc.get('association') or {}
        # Alias migrations require an explicit catalogue refresh; no title reassociation.
        if (doc.get('releaseListContractVersion') != 1 or doc.get('canonical_game_id') != canonical
                or association.get('requestedGameId') != canonical or association.get('canonicalGameId') != canonical
                or association.get('provenance') != 'published_catalog' or association.get('match') != 'canonical'
                or doc.get('requiresFullCatalogFetch') is not False or doc.get('downloadLinksIncluded') is not False
                or not re.fullmatch(r'[a-f0-9]{24}', str(doc.get('catalogRevision') or ''))
                or doc.get('offset') != offset or doc.get('truncated') is True):
            raise _fail()
        if revision and revision != doc['catalogRevision']:raise _fail()
        revision = doc['catalogRevision']
        announced = doc.get('total')
        if type(announced) is not int or announced < 0 or (total is not None and total != announced):raise _fail()
        total = announced
        items = doc.get('items')
        if not isinstance(items, list) or len(items) > PAGE_SIZE:raise _fail()
        for item in items:
            if not isinstance(item, dict):raise _fail()
            rid, source, title = item.get('release_id'), item.get('source'), item.get('title')
            if not all(_text(v, n) for v,n in ((rid,128),(source,128),(title,512))) or rid in seen:raise _fail()
            if item.get('canonical_game_id') != canonical:raise _fail()
            link = item.get('association') or {}
            if (link.get('canonical_game_id') != canonical or link.get('release_id') != rid
                    or link.get('catalogRevision') != revision or link.get('provenance') != 'published_catalog'):raise _fail()
            # Project only summaries. Source-provided URLs/credentials never become hints.
            safe = {k:item[k] for k in ('title','source','source_id','sourceIdentity','sourceIdentityContractVersion','version','release_id','canonical_game_id','size_bytes','content_kind','content_role','requires_base_game','includes_base_game','release_variant','hypervisor_required','releaseMetadata','versionInfo','dateEvidence','bonusEvidence','languageEvidence','languageEvidenceContractVersion','languages','language_count','multi_language','onlinePlay','clientObservationSummary','sizeMeaning','sizes') if k in item}  # onlinePlay
            if pc_scope:
                require_pc_release(item);safe['executionContext']=item['executionContext']
            old = next((s for s in hints if s.get('release_id') == rid), {})
            safe['uploadDate'] = item.get('date') or ''
            safe['canonical_title'] = entry.get('title') or title
            row = build_gsh_row(provider, safe, len(result), compact_index=True)
            preserve_release_facts(old, safe, row)
            row.update(identity_fields(provider,safe))
            for field in ('description','artwork','genres','developers','publishers','screenshots','_gsh_rich'):
                if old.get(field) and not row.get(field):row[field] = old[field]
            row['_gsh_list_context'] = {'canonical_game_id':canonical,'catalog_revision':revision}
            if source_context and known_identity(row.get('source_identity')):row['_gsh_list_context']['source_id'] = row['source_identity']['published_source_id']
            if pc_scope:row['_gsh_list_context'].update(client_domain='gamedeck',execution_revision=row['execution_context']['revision'])
            result.append(row);seen.add(rid)
        next_offset = doc.get('nextOffset')
        if next_offset is None:
            if len(result) != total:raise _fail()
            count('downloads.release_list.rows',len(result))
            return result
        if type(next_offset) is not int or next_offset != offset+len(items) or next_offset <= offset:raise _fail()
        offset = next_offset
    raise StoreDownloadError(tr('Trop de versions pour un seul choix ; affiner le catalogue avant de réessayer.', 'Too many versions for one choice; narrow the catalogue before trying again.'), 'gsh-release-list-limit')


def lists_by_identity(root):
    """Whether the service at ``root`` lists a game's releases by its identity — it is then never searched by title.
    A service that cannot be reached is not searched either: its releases could not be fetched."""
    try:capabilities = fetch_release(root+'/api/discovery/capabilities', operation='downloads.release_caps')
    except StoreDownloadError:return True
    return isinstance(capabilities, dict) and capabilities.get('releaseListContractVersion') == 1


def release_list(provider, entry, stored, *, verified_capabilities=None):
    from .manifest import ManifestProvider
    if not isinstance(provider, ManifestProvider):return None
    # Retain only short error backoffs, never successful private API responses.
    now = time.monotonic()
    state = provider.__dict__.setdefault('_gsh_release_list_backoff', {})
    key = str(entry.get('id') or '')
    for old, (until, _) in list(state.items()):
        if until <= now:state.pop(old, None)
    if key in state:raise StoreDownloadError(*state[key][1])
    try:
        return _read_release_list(provider, entry, stored, verified_capabilities)
    except StoreDownloadError as error:
        if error.retry_after:
            if len(state) >= 32:state.pop(next(iter(state)))
            state[key] = (time.monotonic()+error.retry_after, (str(error), error.code, error.retry_after))
        raise
