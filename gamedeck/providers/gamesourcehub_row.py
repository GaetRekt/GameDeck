"""Pure GameSourceHub manifest row projection."""
from ..core.release_metadata import parse_release, transport_fingerprint, extract_release_traits, clean_canonical_title, steam_appid_from_canonical
from .gamesourcehub_resolver import v121_metadata
from .gamesourcehub_hypervisor import hypervisor_metadata
from .gamesourcehub_compact import compact_row, genres_only; from ..core.company_names import whole_companies
from .gsh_language_evidence import language_projection
from ..core.source_identity import identity_fields
from .gamesourcehub_readiness import release_contract_meta, compact_legacy_uris
from .gamesourcehub_evidence import source_evidence
from .gamesourcehub_rich import rich_metadata, apply_rich_artwork, rich_languages
from .gamesourcehub_transport import (GSH_SCHEMA, _text, _safe_dict, _safe_list, _gsh_uris, _https_artwork, _bounded_extra, _primary_uri, _kind_transport)
def build_gsh_row(owner, item, index, compact_index=None):
    transports = _gsh_uris(item)
    primary = _primary_uri(transports)
    kind, transport = _kind_transport(primary)
    parse_input = {
        'title': item.get('title') or 'Untitled',
        'version': item.get('version') or '',
        'uris': [primary] if primary else [],
        'size': item.get('size_bytes') or 0,
        'uploadDate': item.get('hydra_date') or item.get('uploadDate') or item.get('published_at') or item.get('updated_at') or '',
    }
    parsed = parse_release(parse_input)
    extra = _safe_dict(item.get('extra'))
    description = _text(item.get('description') or extra.get('description') or extra.get('summary') or '', 16000)
    def text_list(*values):
        out = []
        for value in values:
            seq = value if isinstance(value, list) else ([value] if isinstance(value, str) else [])
            for x in seq:
                x = _text(x, 128)
                if x and x.casefold() not in {y.casefold() for y in out}:
                    out.append(x)
        return out[:64]
    genres = genres_only(text_list(item.get('genres'), extra.get('genres'), extra.get('genre')))
    developers = whole_companies(text_list(item.get('developers'), extra.get('developers'), extra.get('developer')))
    publishers = whole_companies(text_list(item.get('publishers'), extra.get('publishers'), extra.get('publisher')))
    external_ids = {**_safe_dict(extra.get('external_ids')), **_safe_dict(item.get('external_ids'))}
    if item.get('igdb_id') not in (None, ''):
        external_ids.setdefault('igdb_id', str(item.get('igdb_id')))
    artwork = _https_artwork(item.get('artwork'))
    if not artwork:
        artwork = _https_artwork(extra.get('artwork'))
    if not artwork:
        for pool in (item, extra):
            artwork = {k: pool[k] for k in ('cover', 'hero', 'logo', 'header', 'icon') if isinstance(pool.get(k), str) and str(pool[k]).startswith('https://')}
            if artwork:
                break
    screenshots=[]
    for pool in (item.get('screenshots'), extra.get('screenshots')):
        for value in _safe_list(pool):
            value=str(value or '').strip()
            if value.startswith('https://') and value not in screenshots:
                screenshots.append(value)
    screenshots=screenshots[:24]
    evidence=source_evidence(item,artwork);rich=rich_metadata(item,extra,getattr(owner,'_rich_memo',None));artwork=apply_rich_artwork(artwork,rich)
    try:
        size_bytes = max(0, int(item.get('size_bytes') or parsed.get('size_bytes') or 0))
    except (TypeError, ValueError):
        size_bytes = int(parsed.get('size_bytes') or 0)
    origin_source = _text(item.get('source') or owner._meta.get('manifest_source') or '', 128)
    capability = _text(item.get('capability') or '', 64);seeders = None
    for value in (item.get('seeders'), item.get('seeds'), item.get('num_seeds'), extra.get('seeders'), extra.get('seeds')):
        try:
            if value is not None and int(value) >= 0:
                seeders = int(value); break
        except (TypeError, ValueError):
            pass
    # GameDeck tiles for games that already had an official Steam identity.
    store = _safe_dict(item.get('store'))
    extra_store = _safe_dict(extra.get('store'))
    steam_appid = None
    for value in (
        item.get('steam_appid'), item.get('steamAppId'), item.get('steam_app_id'), item.get('store_appid'),
        external_ids.get('steam_appid'), external_ids.get('steam'), external_ids.get('steam_store_appid'), external_ids.get('steam_store'),
        store.get('steam_appid'), store.get('steamAppId'), store.get('appid'), store.get('app_id'),
        extra.get('steam_appid'), extra.get('steamAppId'), extra.get('steam_app_id'), extra.get('store_appid'),
        extra_store.get('steam_appid'), extra_store.get('steamAppId'), extra_store.get('appid'), extra_store.get('app_id'),
        steam_appid_from_canonical(item.get('canonical_game_id') or _safe_dict(extra.get('identity')).get('canonical_game_id')),
    ):
        try:
            n = int(value or 0)
        except (TypeError, ValueError):
            n = 0
        if 0 < n < 0x80000000:
            steam_appid = n
            break
    tags = []
    for tag in (origin_source, capability, *[_text(x, 64) for x in _safe_list(item.get('platforms'))]):
        if tag and tag not in tags:
            tags.append(tag)
    release_title = str(item.get('title') or 'Untitled')
    if item.get('version'):
        release_title = f"{release_title} ({item.get('version')})"
    identity = _safe_dict(extra.get('identity'))
    canonical_game_id = _text(item.get('canonical_game_id') or identity.get('canonical_game_id') or '', 256)
    canonical_title = clean_canonical_title(_text(item.get('canonical_title') or identity.get('canonical_title') or '', 512))
    display_title = clean_canonical_title(_text(item.get('display_title') or identity.get('display_title') or rich.get('display_title') or '', 512))
    release_id = _text(item.get('release_id') or identity.get('release_id') or '', 256)
    match_method = _text(item.get('match_method') or identity.get('match_method') or '', 96)
    try: identity_confidence = max(0.0, min(1.0, float(item.get('confidence') if item.get('confidence') is not None else identity.get('confidence') or 0)))
    except (TypeError, ValueError): identity_confidence = 0.0
    identity_ambiguous = bool(item.get('identity_ambiguous') or identity.get('ambiguous'))
    compact_index = bool(item.get('_gamedeck_index_compact')) if compact_index is None else bool(compact_index)
    if compact_index and kind == 'metadata': kind, transport = 'gsh-index', 'deferred'
    traits = extract_release_traits(release_title, item, extra)
    if isinstance(item.get('multiplayer'), bool): traits['multiplayer'] = item.get('multiplayer')
    if isinstance(item.get('coop'), bool): traits['coop'] = item.get('coop')
    modes={str(x).casefold() for x in rich.get('game_modes') or []};mp=rich.get('multiplayer_details') or {}  # Rich data only adds evidence
    if (modes or mp) and not isinstance(item.get('multiplayer'),bool):traits['multiplayer']=bool(traits.get('multiplayer') or modes&{'multiplayer','massively multiplayer online (mmo)','battle royale','split screen'} or mp.get('splitscreen') or int(mp.get('onlinemax') or 0)>1 or int(mp.get('offlinemax') or 0)>1)
    if (modes or mp) and not isinstance(item.get('coop'),bool):traits['coop']=bool(traits.get('coop') or 'co-operative' in modes or mp.get('campaigncoop') or mp.get('lancoop') or mp.get('offlinecoop') or mp.get('onlinecoop') or int(mp.get('onlinecoopmax') or 0)>1 or int(mp.get('offlinecoopmax') or 0)>1)
    if rich_langs := rich_languages(rich): traits['languages']=list(dict.fromkeys([*(traits.get('languages') or []),*rich_langs]));traits['language_count']=len(traits['languages']);traits['multi_language']=len(traits['languages'])>1
    preferred_title=display_title if display_title and not identity_ambiguous and identity_confidence>=.90 else canonical_title
    return compact_row({  # Empty optional fields are not kept (gamesourcehub_compact)
        'provider': owner.id,
        'id': owner._gsh_id(item, index, primary),
        'title': parsed.get('title') or item.get('title') or 'Untitled',
        'identity_title': preferred_title or canonical_title or parsed.get('identity_title') or parsed.get('title') or item.get('title') or 'Untitled',
        'canonical_game_id': canonical_game_id, 'canonical_title': canonical_title, 'display_title':display_title, 'release_id': release_id,
        'catalog_identity': canonical_game_id if canonical_game_id and not identity_ambiguous else '',
        'identity_match_method': match_method, 'identity_confidence': identity_confidence,
        'identity_binding_version': item.get('binding_version') or identity.get('binding_version'), 'identity_ambiguous': identity_ambiguous,
        'source_id': _text(item.get('source_id') or extra.get('source_id') or '', 256), 'index_compact': compact_index,
        'release_title': release_title,
        'search_titles': list(dict.fromkeys([*(parsed.get('search_titles') or []), display_title, canonical_title, *(rich.get('alternative_names') or []), str(item.get('title') or '')])),
        'version': _text(item.get('version') or parsed.get('version') or '', 128),
        'description': description,
        'genres': genres,
        'developers': developers,
        'publishers': publishers,
        'artwork': artwork, **evidence,
        'screenshots': screenshots,
        'external_ids': {str(k)[:64]: str(v)[:256] for k,v in external_ids.items() if str(k).strip() and str(v).strip()},
        'igdb_id': _text(external_ids.get('igdb_id') or item.get('igdb_id') or '', 64),
        'steam_appid': steam_appid,
        'runner': 'auto',
        'kind': kind,
        'transport': transport,
        'transport_fingerprint': transport_fingerprint(primary),
        'identity_unreliable': bool(parsed.get('identity_unreliable')),
        'size_bytes': size_bytes,
        'size_text': _text(item.get('size_text') or '', 64),
        'seeders': seeders,
        'upload_date': _text(item.get('hydra_date') or item.get('uploadDate') or item.get('published_at') or item.get('updated_at') or '', 96),
        'filename_hint': parsed.get('filename_hint') or '',
        'tags': tags,
        'manifest_schema': 'gamesourcehub-index-v1' if compact_index else GSH_SCHEMA,
        'origin_source': origin_source,
        'content_kind': traits.get('content_kind') or 'unknown',
        'page_url': _text(item.get('page_url') or '', 8192),
        'multiplayer': traits.get('multiplayer'),
        'coop': traits.get('coop'),
        'release_store': traits.get('release_store') or '',
        'emulator': traits.get('emulator') or '',
        'languages': traits.get('languages') or [],
        'language_count': int(traits.get('language_count') or 0),
        'multi_language': bool(traits.get('multi_language')),
        'has_dlc': bool(traits.get('has_dlc')),
        'all_dlcs': bool(traits.get('all_dlcs')),
        'dlc_count': int(traits.get('dlc_count') or 0),
        'dlcs': traits.get('dlcs') or [],
        'has_bonus': bool(traits.get('has_bonus')),
        'bonus_count': int(traits.get('bonus_count') or 0),
        'bonuses': traits.get('bonuses') or [],
        'release_group': traits.get('release_group') or '',
        'play_via': [_text(x, 128) for x in _safe_list(item.get('play_via')) if _text(x, 128)],
        'platforms': [_text(x, 64) for x in _safe_list(item.get('platforms')) if _text(x, 64)],
        'release_date': _text(item.get('release_date') or '', 96),
        'published_at': _text(item.get('published_at') or '', 96),
        'updated_at': _text(item.get('updated_at') or '', 96),
        'scraped_at': _text(item.get('scraped_at') or '', 96),
        'capability': capability,
        'uri_ids': [str(x)[:128] for x in _safe_list(item.get('uri_ids')) if str(x).strip()],
        'hydra_date': _text(item.get('hydra_date') or '', 96),
        'hydra_date_kind': _text(item.get('hydra_date_kind') or '', 32),
        'source_added_at': _text(item.get('source_added_at') or item.get('uploadDate') or item.get('published_at') or item.get('hydra_date') or '', 96),
        'download_uris': compact_legacy_uris(item,extra,transports),
        '_gsh_rich':rich, **release_contract_meta(item,extra,transports,getattr(owner,'_meta',{})), 'source_extra': _bounded_extra({k:v for k,v in extra.items() if k not in {'identity','metadata_sources','igdb_name','source_title','source_id','content_kind','full_game','protondb','coop_slots','multi_slots','steam_build_posted','steam_build_latest','build_behind','release_variant','hypervisor_bypass','hypervisor_required','hypervisor_provider','hypervisor_cpu_support','hypervisor_guide_url','hypervisor_requires_virtualization','hypervisor_requires_reboot','hypervisor_requires_test_signing','launch_requirements'}}),
        **v121_metadata(item,extra), **hypervisor_metadata(item,extra), **language_projection(item), **(identity_fields(owner,item) if 'sourceIdentity' in item or 'sourceIdentityContractVersion' in item else {}),
    })
