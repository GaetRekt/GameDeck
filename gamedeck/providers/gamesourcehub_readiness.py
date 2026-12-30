"""GameSourceHub download-contract v2 routing helpers.

GameSourceHub may publish a stable catalogue URL whose actual downloadable target must
be resolved just-in-time.  These helpers keep that state machine small and deterministic:
READY is immediately installable; RUNTIME/RESOLVER are resolved at click time; known
INTERACTIVE/BROKEN links stay visible for diagnostics but are never probed as files.
"""
from __future__ import annotations

from .gsh_download_selection import release_selection_blocked
from .gamesourcehub_contract import structured_download_packages
from .hydra_uri_groups import uri_group_summary
from ..core.i18n import tr

READINESS_STATES = {'ready', 'runtime', 'resolver', 'interactive', 'broken'}
JIT_STATES = {'runtime', 'resolver', 'interactive', 'broken'}
SUPPORTED_CONTRACT_VERSION = 2


def readiness(value, default=''):
    state = str(value or '').strip().casefold().replace('-', '_')
    if state == 'unavailable':state = 'broken'
    if state in {'interactive_required','browser_required','challenge_required','captcha_required'}:state='interactive'
    return state if state in READINESS_STATES else default


def uri_readiness(uri):
    uri = uri if isinstance(uri, dict) else {}
    state = readiness(uri.get('download_readiness'))
    if state:
        return state
    kind = str(uri.get('kind') or '').strip().casefold()
    if kind in {'resolver', 'resolver-only'}:
        return 'resolver'
    if uri.get('aria2c_ready') is True:
        return 'ready'
    return ''


def runtime_resolver_type(uri, version=0):
    uri = uri if isinstance(uri, dict) else {}
    for key in ('runtime_resolver_type', 'resolver_type', 'resolver'):
        value = str(uri.get(key) or '').strip().casefold()
        if value:
            return value[:64]
    # A runtime HTTPS candidate without an explicit resolver is precisely the generic
    # safe-HTTP probe supported by GameSourceHub's ``aria2`` resolver.
    if int(version or 0) >= 2 and readiness(uri.get('download_readiness')) in JIT_STATES and str(uri.get('url') or '').lower().startswith('https://'):
        return 'aria2'
    return ''


def requires_runtime_resolution(uri, version=0):
    uri = uri if isinstance(uri, dict) else {};version=contract_version(uri) or int(version or 0)
    kind = str(uri.get('kind') or '').casefold()
    if kind in {'resolver', 'resolver-only'}:
        return True
    state = readiness(uri.get('download_readiness'))
    if state in {'interactive', 'broken'}:
        return True
    declared = any(str(uri.get(key) or '').strip() for key in ('runtime_resolver_type','runtime_resolver_endpoint','runtime_resolver_id'))
    return state in {'runtime','resolver'} and (int(version or 0) >= 2 or declared)


def as_runtime_uri(uri, version=0):
    """Project a catalogue descriptor into the runtime-resolver lane without mutating it."""
    out = dict(uri) if isinstance(uri, dict) else {};version=contract_version(out) or int(version or 0)
    # Resolve the declared type before writing an inferred legacy state; otherwise a
    # bare legacy ``kind=resolver`` would accidentally become a trusted generic aria2
    # probe and weaken the fail-closed policy.
    rtype = runtime_resolver_type(out,version)
    state = uri_readiness(out) or 'resolver'
    original = str(out.get('kind') or '').strip().casefold()
    if original and original not in {'resolver', 'resolver-only'}:
        out['source_kind'] = original[:32]
    out['kind'] = 'resolver'
    out['download_readiness'] = state
    if rtype:
        out['resolver_type'] = rtype
    return out


def method_rank(method):
    """Stable v2 order: READY/immediate > legacy direct > RUNTIME > RESOLVER > bad states."""
    method = method if isinstance(method, dict) else {}
    if str(method.get('kind') or '').casefold() == 'torrent':
        return 0
    state = readiness(method.get('download_readiness'))
    if state == 'ready':
        return 0
    if not state and str(method.get('kind') or '').casefold() == 'http':
        return 1  # legacy manifests: preserve historical immediate-direct behaviour
    return {'runtime': 2, 'resolver': 3, 'interactive': 90, 'broken': 100}.get(state, 4)


def contract_version(*rows):
    for row in rows:
        if not isinstance(row, dict):
            continue
        # ``contractVersion``: GameSourceHub's camelCase top-level blocks (0.1.162+).
        for key in ('contract_version', 'download_contract_version', 'contractVersion'):
            try:
                value = int(row.get(key))
            except (TypeError, ValueError):
                continue
            if 0 < value < 100:
                return value
    return 0


_SUMMARY_CACHE = {}


def _interned(summary):
    """Share identical summaries between rows.

    100k releases carry only a few dozen distinct summaries; one dict per row cost
    ~18 MiB of resident memory in the 100k-release benchmark. Rows are read-only
    projections, so sharing the same small dict is safe; the cache is bounded.
    """
    if not summary:
        return summary
    key = tuple(sorted(summary.items()))
    hit = _SUMMARY_CACHE.get(key)
    if hit is not None:
        return hit
    if len(_SUMMARY_CACHE) < 4096:
        _SUMMARY_CACHE[key] = summary
    return summary


def _gsh_summary_shape(value):
    """GameSourceHub >= 0.1.155 publishes ``best``/``counts``/``uri_count``.

    Keeping only ``best``/``ready`` left the source sheet's availability row (which
    reads ``best_readiness``) empty for every GameSourceHub release.
    """
    out = {}
    best = readiness(value.get('best'))
    if best:
        out['best_readiness'] = best
    counts = value.get('counts')
    if isinstance(counts, dict):
        for state, count in counts.items():
            state = readiness(state)
            if state and isinstance(count, int) and not isinstance(count, bool) and count > 0:
                out[f'{state}_count'] = min(count, 10_000_000)
    total = value.get('uri_count')
    if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
        out['total_count'] = min(total, 10_000_000)
    return out


def _summary(value):
    """Bound the non-secret summary GameSourceHub publishes; URLs/headers are ignored."""
    if not isinstance(value, dict):
        return {}
    allowed = {
        'status', 'best', 'best_readiness', 'primary_readiness', 'download_readiness',
        'total', 'total_count', 'ready', 'ready_count', 'runtime', 'runtime_count',
        'resolver', 'resolver_count', 'interactive', 'interactive_count', 'broken', 'broken_count',
    }
    out = {}
    for key, raw in value.items():
        key = str(key or '')[:64]
        if key not in allowed:
            continue
        if isinstance(raw, bool):
            out[key] = raw
        elif isinstance(raw, int):
            out[key] = max(0, min(raw, 10_000_000))
        elif isinstance(raw, str):
            out[key] = raw.strip()[:96]
    for key, raw in _gsh_summary_shape(value).items():
        out.setdefault(key, raw)
    return out


def summarize_uris(uris):
    counts = {state: 0 for state in READINESS_STATES}
    total = 0
    for uri in uris or []:
        if not isinstance(uri, dict):
            continue
        total += 1
        state = uri_readiness(uri)
        if state:
            counts[state] += 1
    out = {'total_count': total}
    for state in ('ready', 'runtime', 'resolver', 'interactive', 'broken'):
        if counts[state]:
            out[f'{state}_count'] = counts[state]
    for state in ('ready', 'runtime', 'resolver', 'interactive', 'broken'):
        if counts[state]:
            out['best_readiness'] = state
            break
    return out


def _download_options_summary(item,extra):
    value=item.get('download_options_summary') if isinstance(item.get('download_options_summary'),dict) else extra.get('download_options_summary')
    if not isinstance(value,dict):return {}
    out={}
    for key in ('schema','best_option_id'):
        if value.get(key) not in (None,''):out[key]=str(value.get(key)).strip()[:128]
    for key in ('option_count','multipart_groups','mirror_groups','incomplete_multipart','partial_count'):
        raw=value.get(key)
        if isinstance(raw,bool):out[key]=raw
        elif isinstance(raw,int) and not isinstance(raw,bool):out[key]=max(0,min(raw,1000000))
    methods=value.get('methods')
    if isinstance(methods,list):out['methods']=[str(x).strip()[:32] for x in methods[:16] if str(x).strip()]
    return out


def release_contract_meta(item, extra, uris, meta=None):
    item = item if isinstance(item, dict) else {}
    extra = extra if isinstance(extra, dict) else {}
    meta = meta if isinstance(meta, dict) else {}
    out = {'gsh_selection_blocked': release_selection_blocked(item)}
    version = contract_version(item, extra, meta, *(x for x in list(uris or [])[:64] if isinstance(x,dict)))
    published = item.get('download_summary') if isinstance(item.get('download_summary'), dict) else extra.get('download_summary')
    if not version and _gsh_v2_signal(published, uris):
        # GameSourceHub catalogues do not repeat ``contract_version`` on each release:
        # its per-release summary and runtime endpoints *are* the v2 contract.
        version = SUPPORTED_CONTRACT_VERSION
    if version:
        out['download_contract_version'] = version
    state = readiness(item.get('download_readiness') or extra.get('download_readiness'))
    if state:
        out['download_readiness'] = state
    for key in ('runtime_resolver_type', 'runtime_resolver_endpoint', 'runtime_resolver_id', 'runtime_resolver_status', 'runtime_resolver_reason'):
        value = item.get(key) if item.get(key) not in (None, '') else extra.get(key)
        value = str(value or '').strip()
        if value:
            out[key] = value[:256]
    summary = _summary(published) or summarize_uris(uris)
    if summary:
        out['download_summary'] = _interned(summary)
    packages=structured_download_packages(item,extra)
    if packages:
        out['download_packages']=packages
        has_hydra43=any(isinstance(root,dict) and (root.get('uriGroups') is not None or root.get('uri_groups') is not None) for root in (item,extra))
        has_options=any(isinstance(root,dict) and any(root.get(k) not in (None,{},[]) for k in ('download_options','downloadOptions','download_packages','downloadPackages')) for root in (item,extra))
        out['download_package_contract']='hydra-4.3-uri-groups' if has_hydra43 and not has_options else 'gamesourcehub-download-options-v1'
        if has_hydra43:
            hs=uri_group_summary(item,extra)
            out['hydra43_uri_groups']=True
            out['hydra43_group_count']=int(hs.get('group_count') or 0)
            out['hydra43_complete_method_count']=int(hs.get('complete_method_count') or 0)
    options_summary=_download_options_summary(item,extra)
    if options_summary:out['download_options_summary']=options_summary
    return out


def _gsh_v2_signal(summary, uris=None):
    """The per-release summary GameSourceHub >= 0.1.155 always publishes (best + counts)."""
    return isinstance(summary, dict) and bool(readiness(summary.get('best'))) and isinstance(summary.get('counts'), dict)


def compact_legacy_uris(item,extra,uris):
    """Keep JIT fallbacks when a structured topology exists.

    Runtime mirrors are also flattened from Hydra 4.3 ``uriGroups`` so GSH 0.1.188
    can resolve a hoster group even when it no longer duplicates every mirror in the
    legacy flat ``uris[]`` compatibility lane.
    """
    packages=structured_download_packages(item,extra)
    if not packages:return uris
    version=contract_version(item,extra,*(x for x in list(uris or [])[:64] if isinstance(x,dict)))
    out=[x for x in (uris or []) if isinstance(x,dict) and requires_runtime_resolution(x,version)]
    seen={str(x.get('url') or '') for x in out}
    for pkg in packages:
        for method in pkg.get('methods') or []:
            if not isinstance(method,dict):continue
            for part in method.get('parts') or []:
                if not isinstance(part,dict):continue
                for desc in part.get('mirrors') or []:
                    if not isinstance(desc,dict):continue
                    url=str(desc.get('url') or '')
                    if url and url not in seen and requires_runtime_resolution(desc,version):
                        out.append(desc);seen.add(url)
                        if len(out)>=256:return out
    return out


def route_reason(state, resolver=''):
    state = readiness(state)
    if state == 'ready':
        return tr('Prête · téléchargement immédiat', 'Ready · immediate download')
    if state == 'runtime':
        return tr('Lien obtenu au lancement du téléchargement', 'Link fetched when the download starts')
    if state == 'resolver':
        return tr('Lien vérifié au moment du choix', 'Link checked when chosen')
    if state == 'interactive':
        return tr('Une vérification est à faire sur la page de l’hébergeur', 'A check is to be done on the host’s page')
    if state == 'broken':
        return tr('Lien annoncé indisponible', 'Link announced unavailable')
    return tr('Disponibilité non précisée par la source', 'Availability not given by the source')
