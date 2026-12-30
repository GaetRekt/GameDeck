"""Runtime multipart methods for GameSourceHub releases.

GameSourceHub publishes a split archive whose volumes sit on hoster pages (FitGirl:
DataNodes / FuckingFast / FileKeeper, ``Game.part01.rar`` … ``partNN``) as *one*
``download_options`` option: one group per volume, each with its mirror pages. Up to
an earlier version turned every page into its own resolver method ("Part 01/02",
"Part 02/02", …): picking one downloaded a single volume and the extraction could
only fail. Here a complete option becomes one method per hoster that serves every
volume; at install time each volume is resolved in turn (other hosters as per-volume
fallback) and the volumes are downloaded together as one multipart transfer.
"""
from __future__ import annotations

from .gsh_plan_identity import runtime_plan_token
import re
import urllib.parse

from ..core.direct_hoster import can_resolve_known_hoster
from .gamesourcehub_readiness import readiness, requires_runtime_resolution, route_reason
from .gsh_resolution_guard import apply_package
from ..core.i18n import tr

MAX_VOLUMES = 128
_REAL_NAME = re.compile(r'\.(?:rar|zip|7z|r\d{2,3}|z\d{2,3}|\d{3}|iso|bin|exe|tar|gz|xz|zst)$', re.I)


def _rows(value):
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _host(uri):
    try:
        return str(uri.get('host') or urllib.parse.urlsplit(str(uri.get('url') or '')).hostname or '').casefold().removeprefix('www.')
    except ValueError:
        return ''


def _https(uri):
    return str(uri.get('url') or '').strip().casefold().startswith('https://')


def _ready_direct(uri, version):
    url=str(uri.get('url') or '')
    return (_https(uri) and readiness(uri.get('download_readiness'))=='ready'
            and not requires_runtime_resolution(uri,version)
            and str(uri.get('kind') or '').casefold() not in {'torrent','magnet'}
            and not urllib.parse.urlsplit(url).path.casefold().endswith('.torrent'))


def _runtime_parts(method, version):
    """Volumes of a complete runtime multipart method, or [] when it is not one."""
    if not isinstance(method, dict) or method.get('partial'):
        return []
    parts = _rows(method.get('parts'))
    modern=bool(method.get('gsh_topology_display_v1'))
    if len(parts)==1 and not method.get('gsh_topology_display_v1'):return []
    if len(parts) < 1 or len(parts) > MAX_VOLUMES:
        return []
    out = []
    for part in parts:
        mirrors = [x for x in _rows(part.get('mirrors')) if _https(x) and (requires_runtime_resolution(x, version) or modern and _ready_direct(x,version))
                   and readiness(x.get('download_readiness')) not in {'interactive', 'broken'}]
        if not mirrors:
            return []  # a volume without any usable page: the set cannot be installed
        out.append({'gsh_group_id':str(part.get('part_id') or ''),'filename': str(part.get('filename') or mirrors[0].get('filename') or '')[:255], 'mirrors': mirrors})
    if modern and not any(requires_runtime_resolution(u,version) for part in out for u in part['mirrors']):return []
    return out


def runtime_multipart_variants(base, row):
    """``(methods, covered_urls)``: grouped methods and the pages they replace."""
    from .gamesourcehub_transport import _host_service
    version = row.get('download_contract_version')
    base_id = str(row.get('id') or '')
    methods, covered = [], set()
    for pkg in _rows(row.get('download_packages')):
        for method in _rows(pkg.get('methods')):
            if method.get('gsh_topology_display_v1'):covered.update(str(x.get('url') or '') for x in _rows(row.get('download_uris')))
            if method.get('partial'):
                # A split set with missing volumes cannot be installed; its pages must not
                # come back as "Part 01/02" single-volume methods either.
                covered.update(str(x.get('url') or '') for p in _rows(method.get('parts')) for x in _rows(p.get('mirrors'))
                               if requires_runtime_resolution(x, version))
                continue
            volumes = _runtime_parts(method, version)
            if not volumes:
                continue
            for volume in volumes:
                covered.update(str(x.get('url') or '') for x in volume['mirrors'])
            hosts = [h for h in dict.fromkeys(_host(x) for x in volumes[0]['mirrors']) if h]
            # One method per hoster serving every volume (the user picks the hoster, as
            # for single-file releases); the other hosters remain per-volume fallbacks.
            # Hydra 4.3 normalization has *already* emitted one method per hoster,
            # so do not expand its fallback mirrors a second time.
            if method.get('hydra43_host_method'):
                primary=_host(volumes[0]['mirrors'][0]) if volumes and volumes[0]['mirrors'] else ''
                complete=[primary] if primary and all(any(_host(x)==primary for x in v['mirrors']) for v in volumes) else [None]
            else:
                complete = [h for h in hosts if all(any(_host(x) == h for x in v['mirrors']) for v in volumes)] or [None]
            for host in complete:
                parts = []
                for v in volumes:
                    ordered = sorted(v['mirrors'], key=lambda x: 0 if host and _host(x) == host else 1)
                    parts.append({'gsh_group_id':v['gsh_group_id'],'filename': v['filename'], 'uris': ordered})
                primary = [p['uris'][0] for p in parts]
                if all(_ready_direct(x,version) for x in primary):continue  # already offered by the direct lane
                label = _host_service(host or primary[0].get('url') or '') or 'GameSourceHub'
                owner = 'GameDeck' if all(can_resolve_known_hoster(str(x.get('url') or '')) for x in primary if not _ready_direct(x,version)) else 'GameSourceHub'
                states = [readiness(x.get('download_readiness'), 'resolver') for x in primary]
                state = 'runtime' if all(s in {'runtime', 'ready'} for s in states) else 'resolver'
                token = runtime_plan_token(base_id, str(method.get('option_id') or ''), parts)
                variant = f'resolver-multi-{token}'
                item = dict(base)
                item.update({
                    'id': f'{base_id}::method:{variant}', 'base_id': base_id, 'variant_id': variant,
                    'method_label': tr(f'Direct · {label} · {len(parts)} '+(('groupes' if len(parts)>1 else 'groupe') if method.get('requires_resolved_file_listing') else ('volumes' if len(parts)>1 else 'volume'))+f' · résolu au clic par {owner}', f'Direct · {label} · {len(parts)} '+(('groups' if len(parts)>1 else 'group') if method.get('requires_resolved_file_listing') else ('volumes' if len(parts)>1 else 'volume'))+f' · resolved on click by {owner}'),
                    'method_uri_count': sum(len(p['uris']) for p in parts), 'method_file_count': len(parts),
                    'kind': 'resolver', 'transport': 'gamesourcehub-resolver', 'url': str(primary[0].get('url') or ''),
                    'filename': parts[0]['filename'], 'download_uris': [x for p in parts for x in p['uris']],
                    'resolver_parts': parts, 'method_hosts': [label], 'executable': False,
                    'download_readiness': state, 'download_route_reason': route_reason(state, owner),
                    'gsh_option_id': str(method.get('option_id') or '')[:128], 'gsh_method_id':str(method.get('method_id') or '')[:128], 'package_id':str(pkg.get('package_id') or '')[:128],
                })
                item['requires_resolved_file_listing']=bool(method.get('requires_resolved_file_listing'))
                item['displayLabel']=(primary[0].get('displayLabel') if len(parts)==1 else '') or method.get('displayLabel') or ''
                types=sorted({str(x.get('runtime_resolver_type') or x.get('resolver_type') or '') for x in primary if not _ready_direct(x,version)})
                types=[t for t in types if re.fullmatch(r'[a-z0-9_-]{1,64}',t)]
                item['resolver']=types[0] if len(types)==1 else 'mixed' if types else ''
                methods.append(apply_package(item,pkg))
    return methods, covered


def resolve_multipart(provider, item):
    """Resolve every volume (first working page wins) into one multipart HTTP item."""
    volumes = _rows(item.get('resolver_parts'))
    if not volumes:
        raise RuntimeError(tr('méthode multipart sans volume', 'multipart method without a volume'))
    parts, owners = [], []
    for index, volume in enumerate(volumes, 1):
        errors = []
        for uri in _rows(volume.get('uris')):
            sub = {k: v for k, v in item.items() if k not in {'resolver_parts', 'parts'}}
            sub.update({'kind': 'resolver', 'url': str(uri.get('url') or ''), 'download_uris': [uri],
                        'filename': str(volume.get('filename') or uri.get('filename') or '')[:255]})
            try:
                resolved = {'parts':[dict(uri)]} if _ready_direct(uri,item.get('download_contract_version')) else provider.resolve_download(sub)
            except Exception as exc:
                if getattr(exc,'authoritative',False):raise
                errors.append(str(exc)[:300])
                continue
            got = _rows(resolved.get('parts')) or ([{'url': resolved.get('url'), 'filename': resolved.get('filename')}] if resolved.get('url') else [])
            if not got:
                errors.append(tr('aucun fichier', 'no file'))
                continue
            wanted = str(volume.get('filename') or '')
            for part in got:
                part = dict(part)
                # The catalogue name comes from the release page and is consistent across
                # volumes; hosters often rename (``download.bin``, ids). Extraction needs
                # one ``name.partNN.ext`` sequence side by side.  An opaque share id
                # (GoFile/Rootz/PixelDrain links imported from Hydra 4.3 groups) is not a
                # name — the hoster's real file name wins then.
                if wanted and len(got) == 1 and (_REAL_NAME.search(wanted) or not _REAL_NAME.search(str(part.get('filename') or ''))):
                    part['filename'] = wanted
                elif not str(part.get('filename') or '').strip():
                    part['filename'] = f'volume{index:03d}.bin'
                if not _REAL_NAME.search(str(part.get('filename') or '')):
                    # A ready link named by its hoster id — the hoster says the real name.
                    from ..core.direct_hoster_extra import pixeldrain_name
                    real = pixeldrain_name(str(part.get('url') or ''))
                    if _REAL_NAME.search(real):
                        part['filename'] = real
                part.update(gsh_group_id=str(volume.get('gsh_group_id') or ''),source_uri_id=str(uri.get('uri_id') or ''))
                parts.append(part)
            owners.append(str(resolved.get('resolver') or ''))
            break
        else:
            name = str(volume.get('filename') or f'volume {index}')
            detail = errors[-1] if errors else tr('aucun lien', 'no link')
            raise RuntimeError(tr(f'Volume {index}/{len(volumes)} ({name}) introuvable sur tous les hébergeurs : {detail}', f'Volume {index}/{len(volumes)} ({name}) not found on any host: {detail}'))
    out = {k: v for k, v in item.items() if k != 'resolver_parts'}
    out.update({
        'kind': 'http', 'transport': 'http-multipart', 'url': parts[0]['url'], 'filename': parts[0].get('filename') or '',
        'parts': parts, '_trusted_hoster_resolution': True, 'download_readiness': 'ready',
        'requires_resolved_file_listing': False, 'method_file_count': len(parts),
        'resolver_status': 'ready', 'resolver': next((x for x in owners if x), 'hoster'),
        'download_route_reason': route_reason('ready', 'hoster'),
    })
    return out
