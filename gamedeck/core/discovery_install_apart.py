"""The commit of a Store selection when another process writes the catalogue (`catalog_apart`)."""
from .discovery_install_locks import commit_locks, file_generation
from .discovery_selection import answer, publish_provider
from .catalog_common import stable_catalog_id
from ..providers.gsh_store_provider import DiscoveryStoreProvider
from .i18n import tr

PATIENCE_S=30.0      # for the locks, once the other process has prepared the catalogue


class _Locks:
    """The locks of a commit, in the same order, for each of the two moments the other process needs them."""
    def __init__(self, app):self.app,self.held=app,None

    def acquire(self):
        pm=self.app.providers
        held=commit_locks(self.app,pm._load_lock,pm.store.lock,self.app.settings.store.lock,self.app.catalog.store.lock,timeout=PATIENCE_S)
        held.__enter__();self.held=held

    def release(self):
        held,self.held=self.held,None
        if held is not None:held.__exit__(None,None,None)


def commit_apart(app, host, config, card, sources, fingerprint, current_fingerprint, verified_provider, attach):
    """As `commit_selection`. The source is put in the
    registry just before the catalogue that names it takes its place, and leaves it if that does not happen."""
    pm=app.providers;cat=app.catalog;pid=config['id'];cid=stable_catalog_id('explicit:'+card['id'])
    paths=(pm.store.path,app.settings.store.path);seen={};before=[]
    def check(publish):
        if fingerprint!=current_fingerprint():raise RuntimeError(tr('Réglage du catalogue en ligne modifié entre-temps ; réessayer', 'The online catalog’s setting changed meanwhile; try again'))
        if app._metadata_shutdown.is_set():raise RuntimeError(tr('Le Catalogue est en cours d’arrêt', 'The Catalog is shutting down'))
        generations=tuple(file_generation(path) for path in paths)
        if not before and generations!=seen.setdefault('generations',generations):raise RuntimeError(tr('Données modifiées pendant la préparation ; actualiser le catalogue', 'Data changed during the preparation; refresh the Store'))
        configs=pm._rows();existing=next((row for row in configs if row.get('id')==pid),None)
        if existing and any(existing.get(k)!=config[k] for k in ('type','url','enabled')):
            raise RuntimeError(tr('Source Store modifiée ou désactivée ; vérifier sa configuration', 'Store source changed or disabled; check its configuration'))
        if existing and not before and not isinstance(pm.providers.get(pid),DiscoveryStoreProvider):raise RuntimeError(tr('Source Store indisponible', 'Store source unavailable'))
        if publish and existing is None:
            before.append(configs);pm.store.save(configs+[config])
    def published():
        publish_provider(pm,pid,pm.providers.get(pid) or verified_provider,verified_provider,bool(before))
        before.clear()
    def no_longer():raise RuntimeError(tr('Catalogue occupé ; réessayer dans quelques secondes', 'Catalog busy; try again in a few seconds'))
    try:
        done=host.write('add_store_selection',[card,sources,attach],{},no_longer,[cid,*([attach] if attach else [])],lock=_Locks(app),ready=check,done=published)
    finally:
        if before:
            with pm.store.lock:pm.store.save(before[0])
    if done.get('conflict'):raise RuntimeError(done['conflict'])
    if done['known']:return {'ok':True,'created':False,'entry':done['entry']}
    return answer(cid,done['created'],done['entry'],sources)
