"""Commit one verified Store selection without overwriting existing user metadata."""
from .discovery_install_locks import commit_locks, file_generation
from .catalog_common import _jcopy, stable_catalog_id
from .discovery_selection import put_selection, answer, publish_provider
from ..providers.gsh_store_provider import DiscoveryStoreProvider
from .i18n import tr


def retain_store_selection(providers, game):
    registry=getattr(providers,'providers',{})
    return any(isinstance(p:=registry.get(s.get('provider')),DiscoveryStoreProvider) and p.enabled
               and s.get('canonical_game_id') not in p._checked_canonical_ids for s in game.get('sources') or [])


def commit_selection(app, config, card, sources, fingerprint, current_fingerprint, verified_provider, attach=None):
    pm=app.providers;cat=app.catalog;pid=config['id']
    if (not isinstance(verified_provider,DiscoveryStoreProvider) or verified_provider.url!=config['url']
            or getattr(verified_provider,'_gsh_source_identity_contract',None)!=1):raise RuntimeError(tr('Contrat Store non vérifié', 'Store contract not verified'))
    host=getattr(cat,'_apart',None)
    if host is not None and host.wanted():
        from .discovery_install_apart import commit_apart
        return commit_apart(app,host,config,card,sources,fingerprint,current_fingerprint,verified_provider,attach)
    # Registry reload owns this order too. Network reads happen before these locks.
    with commit_locks(app,pm._load_lock,pm.store.lock,app.settings.store.lock,cat.store.lock):
        paths=(pm.store.path,app.settings.store.path,cat.store.path)
        generations=tuple(file_generation(path) for path in paths)
        if fingerprint!=current_fingerprint():raise RuntimeError(tr('Réglage du catalogue en ligne modifié entre-temps ; réessayer', 'The online catalog’s setting changed meanwhile; try again'))
        stop=getattr(cat,'cancel_event',None)
        if (stop and stop.is_set()) or app._metadata_shutdown.is_set():raise RuntimeError(tr('Le Catalogue est en cours d’arrêt', 'The Catalog is shutting down'))
        cid=stable_catalog_id('explicit:'+card['id'])
        from .catalog_metadata_write_cache import retire_for_metadata_write
        retire_for_metadata_write(cat)
        doc=cat._doc()
        done=put_selection(cat,doc,card,sources,attach)
        if done.get('conflict'):raise RuntimeError(done['conflict'])
        if done['known']:return {'ok':True,'created':False,'entry':_jcopy(done['entry'])}
        configs=pm._rows();existing=next((row for row in configs if row.get('id')==pid),None)
        if existing and any(existing.get(k)!=config[k] for k in ('type','url','enabled')):
            raise RuntimeError(tr('Source Store modifiée ou désactivée ; vérifier sa configuration', 'Store source changed or disabled; check its configuration'))
        provider=pm.providers.get(pid)
        if existing and not isinstance(provider,DiscoveryStoreProvider):raise RuntimeError(tr('Source Store indisponible', 'Store source unavailable'))
        provider=provider or verified_provider
        game=done['entry']
        with commit_locks(app,cat.commit_lock):
            if generations!=tuple(file_generation(path) for path in paths):raise RuntimeError(tr('Données modifiées pendant la préparation ; actualiser le catalogue', 'Data changed during the preparation; refresh the Store'))
            added=existing is None
            if added:pm.store.save(configs+[config])
            try:cat.store.save(doc)
            except BaseException:
                if added:pm.store.save(configs)
                raise
        publish_provider(pm,pid,provider,verified_provider,added)
        if not app._metadata_shutdown.is_set():cat._seed_read_cache(doc)
        return answer(cid,done['created'],game,sources)
