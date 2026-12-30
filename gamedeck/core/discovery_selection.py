"""A game selected in the online Store, as the catalogue holds it."""
import time
from .catalog_common import _jcopy, stable_catalog_id, normalize_title
from .i18n import tr


def put_selection(cat, doc, card, sources, attach=None):
    """The selected game put in the catalogue document: `entry`, `created` when it is a new one, `known` when the
    catalogue already had it and nothing changed — or `conflict`, why it cannot be."""
    canonical=card['id'];identity='explicit:'+canonical;cid=stable_catalog_id(identity)
    target=None
    for old in doc['games']:
        same_app=bool(card.get('store_appid')) and old.get('store_appid')==card['store_appid']
        if old.get('id')==cid or same_app:
            # `attach`: the entry the preparation found without a version the service serves. Its identity may be
            # written the way an older version wrote it; the official store AppID is then what both must share.
            if attach and old.get('id')==attach and (same_app or old.get('identity')==identity):target=old;break
            if old.get('identity')!=identity:return {'conflict':tr('Association locale existante différente ; vérifier le catalogue', 'Existing local association differs; check the catalog')}
            return {'known':True,'created':False,'entry':old}
    stored=[cat._source(s) for s in sources]
    now=int(time.time())
    game={'id':cid,'identity':identity,'title':card['title'],'title_key':normalize_title(card['title']),
          'description':card.get('description') or '', 'artwork':{**cat._steam_cdn_art(card.get('store_appid')),**(card.get('artwork') or {})},
          'store_appid':card.get('store_appid') or None,'sources':cat._persist_sources(stored),'source_count':len(stored),
          'enrichment':cat._source_enrichment(stored,card['title']),'installed':False,'stale':False,'created_at':now,'updated_at':now}
    if target is not None:
        # The service's versions join the entry; what the entry already held — the player's changes included — stays.
        held={(x.get('provider'),x.get('id')) for x in target.get('sources') or [] if isinstance(x,dict)}
        target['sources']=[*(target.get('sources') or []),*[x for x in game['sources'] if (x.get('provider'),x.get('id')) not in held]]
        target.update(source_count=len(target['sources']),stale=False,updated_at=now);game=target
    else:
        cat._apply_installed(game,None)
        doc['games'].append(game)
    return {'known':False,'created':target is None,'entry':game}


def answer(cid, created, entry, sources):
    return {'ok':True,'created':created,'entry':_jcopy(entry),
            'choices':{'ok':True,'fresh_release_list':True,'catalog_id':cid,'items':_jcopy(sources),'count':len(sources)}}


def publish_provider(pm, pid, provider, verified_provider, added):
    # Publish the provider without rebuilding unrelated live providers or their flights.
    provider._gsh_source_identity_contract=verified_provider._gsh_source_identity_contract
    provider._gsh_verified_service_origin=verified_provider._gsh_verified_service_origin
    if added:pm.providers={**pm.providers,pid:provider}
    with provider._row_cache_lock:
        provider._normalized_rows=None;provider._checked_canonical_ids=set()
