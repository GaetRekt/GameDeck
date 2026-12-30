"""Allowlisted, read-only Store v1 contract; never return download credentials."""
import re
from .gsh_execution_context import scope_supported, project_execution
from .gsh_link_quality import capabilities as link_capabilities
from urllib.parse import quote
from .i18n import tr

KINDS = {'collections', 'collection', 'detail', 'releases', 'revision'}
TTL = {'collections':300, 'collection':120, 'detail':900, 'releases':120, 'revision':30}


def identifier(options, field):
    value = str((options if isinstance(options, dict) else {}).get(field) or '')
    return value if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9:_-]{0,179}', value) else ''


def path(kind, options):
    if kind == 'collection':
        value = identifier(options, 'collection')
        return 'collections/' + quote(value, safe='') if value else ''
    if kind in {'detail', 'releases'}:
        value = identifier(options, 'id')
        return 'games/' + quote(value, safe='') + ('/releases' if kind == 'releases' else '') if value else ''
    return kind


def capabilities(doc):
    return {key:doc.get(key) is True for key in (
        'supportsCatalogFreeBrowse', 'supportsCatalogFreeInstall', 'canonicalGameDetail',
        'revisionChecking', 'splitScreenFiltering', 'ratingsArePopularity') } | {
        'executionContextContractVersion':1 if scope_supported(doc) else 0,
        'clientDomainFiltering':scope_supported(doc),'clientDomainParameter':'client_domain',
        'clientDomainValues':['gamedeck'] if scope_supported(doc) else [],
        'storeContractVersion':1 if doc.get('storeContractVersion') == 1 else 0,
        'catalogRevision':str(doc.get('catalogRevision') or '')[:100],
        'installerHintsContractVersion':1 if doc.get('installerHintsContractVersion')==1 else 0,
        'installerHintsRequirePayloadVerification':doc.get('installerHintsRequirePayloadVerification') is True,
        'communityLaunchersCatalogSupported':doc.get('communityLaunchersCatalogSupported') is True,
        'communityLaunchersContractVersion':1 if type(doc.get('communityLaunchersContractVersion')) is int and doc['communityLaunchersContractVersion']==1 else 0,
        'mediaRolesExplicit':doc.get('mediaRolesExplicit') is True,
        'storeRevision':str(doc.get('storeRevision') or '')[:100]} | link_capabilities(doc)


def normalize(kind, doc, origin, game, items, offset, limit):
    if not isinstance(doc, dict):return {'ok':False, 'error':tr('Contrat Store non reconnu', 'Store contract not recognised')}
    if kind == 'revision':
        return {'ok':True, **{key:str(doc.get(key) or '')[:100] for key in ('catalogRevision','storeRevision','rankingsUpdatedAt')}}
    if kind == 'collections':
        result=[]
        for row in (doc.get('items') if isinstance(doc.get('items'), list) else [])[:40]:
            if not isinstance(row, dict) or not identifier(row,'id'):continue
            result.append({key:str(row.get(key) or '')[:140] for key in ('id','title','provider','strategy')} |
                          {'available':row.get('available') is True,'heuristic':row.get('heuristic') is True,'stale':row.get('stale') is True})
        return {'ok':True,'items':result}
    if kind == 'detail':
        card=doc.get('card') if isinstance(doc.get('card'),dict) else {}
        meta=doc.get('metadata') if isinstance(doc.get('metadata'),dict) else {}
        # Canonical identity must agree before metadata can enrich a card.
        cid=str(doc.get('canonical_game_id') or '')
        if not cid or card.get('canonical_game_id') != cid or meta.get('canonical_game_id',cid) != cid:
            return {'ok':False,'error':tr('Identité canonique incohérente', 'Inconsistent canonical identity')}
        item=game({**card,**meta},origin)
        return {'ok':bool(item),'item':item}
    raw=doc.get('items') if isinstance(doc.get('items'),list) else []
    if kind == 'collection':
        result=items(raw,origin)
    else:
        result=[]
        for row in raw[:limit]:
            if not isinstance(row,dict):continue
            result.append({key:str(row.get(key) or '')[:240] for key in ('release_id','title','source','version','date','content_kind')} | project_execution(row) |
                          {'requires_base_game':row.get('requires_base_game') is True,'readiness':'not_checked'})
    try: total=max(len(result),min(100000,int(doc.get('total') or len(result))))
    except (ValueError,TypeError,OverflowError):total=len(result)
    return {'ok':True,'items':result,'total':total,'has_more':doc.get('nextOffset') is not None if 'nextOffset' in doc else offset+len(result)<total,
            'canonical_game_id':str(doc.get('canonical_game_id') or '')[:180],
            'provider':str(doc.get('provider') or 'GameSourceHub')[:100],
            'strategy':str(doc.get('strategy') or doc.get('metric') or '')[:140],
            'heuristic':doc.get('heuristic') is True,'stale':doc.get('stale') is True}


def invalidate_revision(cache, origin_prefix, token_hash, previous, current):
    """A revision read invalidates only this origin's derived RPC cache, never disk."""
    # Older /revision endpoints omit link health; omission is not a rollback.
    fields=tuple(key for key in ('catalogRevision','storeRevision','linkQualityRevision') if key in current)
    after=tuple(current.get(key,'') for key in fields)
    before=tuple((previous or {}).get(key,'') for key in fields)
    if not any(after) or after==before:return False
    for key in list(cache):
        if key[1]==token_hash and key[0].startswith(origin_prefix):cache.pop(key,None)
    return True
