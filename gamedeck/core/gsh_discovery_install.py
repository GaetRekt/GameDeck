"""Explicit installation preparation from a configured Discovery origin, not UI URLs."""
import hashlib
import os
import re
from urllib.parse import quote
from .gsh_discovery import discovery_candidates, resolve_discovery_entry, _normalize
from .catalog_match import _title_compatible
from .source_identity import known_identity
from .redaction import redact_text
from .runtime_metrics import observed
from .gsh_execution_context import scope_supported
from .discovery_install_commit import commit_selection
from ..providers.gsh_store_provider import DiscoveryStoreProvider
from ..providers.gamesourcehub_release_list import release_list
from ..providers.gamesourcehub_download_http import fetch_release, StoreDownloadError
from .i18n import tr


def configuration_fingerprint(app):
    return (tuple(discovery_candidates(app)),str(app.settings.get().get('gsh_discovery_url') or ''),
            hashlib.sha256(os.environ.get('GAMEDECK_GSH_DISCOVERY_TOKEN','').encode()).hexdigest())


def served(entry):
    return any(isinstance(s,dict) and s.get('manifest_schema')=='gamesourcehub-index-v1' for s in entry.get('sources') or [])


@observed('discovery.prepare_install', memory=True)
def prepare_discovery_install(app, canonical, expected_title=''):
    if (not isinstance(canonical,str) or not re.fullmatch(r'(?:pc:(?:steam|igdb):[1-9][0-9]{0,11}|pc:title:[a-f0-9]{16})',canonical)
            or not isinstance(expected_title,str) or not expected_title.strip() or len(expected_title)>240):
        return {'ok':False,'error':tr('Ce jeu n’est pas reconnu par le catalogue en ligne', 'This game is not recognised by the online catalog')}
    appid=int(canonical.split(':')[-1]) if canonical.startswith('pc:steam:') else 0
    if appid>=0x80000000:return {'ok':False,'error':tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
    lock=app._discovery_install_lock
    if not lock.acquire(blocking=False):return {'ok':False,'error':tr('Un autre jeu du catalogue en ligne est déjà en préparation', 'Another game of the online catalog is already being prepared')}
    try:
        if app._metadata_shutdown.is_set():raise RuntimeError(tr('Le Catalogue est en cours d’arrêt', 'The Catalog is shutting down'))
        existing=resolve_discovery_entry(app,canonical,appid,expected_title)
        # A local entry ends the preparation only when the service still serves one of its versions: an entry left by
        # a source that no longer answers hid the service's own versions.
        if existing and served(existing):return {'ok':True,'created':False,'entry':existing}
        fingerprint=configuration_fingerprint(app)
        if not fingerprint[0]:raise RuntimeError(tr('Aucun catalogue en ligne n’est réglé', 'No online catalog is set up'))
        root=fingerprint[0][0][1]
        caps=fetch_release(root+'/api/discovery/capabilities',operation='discovery.install_caps')
        if (not isinstance(caps,dict) or caps.get('supportsCatalogFreeInstall') is not True
                or type(caps.get('releaseListContractVersion')) is not int or caps['releaseListContractVersion']!=1
                or type(caps.get('sourceIdentityContractVersion')) is not int or caps['sourceIdentityContractVersion']!=1):
            raise RuntimeError(tr('Le catalogue en ligne n’installe pas ce jeu seul ; passer par le catalogue local', 'The online catalog does not install this game by itself; go through the local catalog'))
        detail=fetch_release(root+'/api/discovery/games/'+quote(canonical,safe='')+('?client_domain=gamedeck' if scope_supported(caps) else ''),operation='discovery.install_detail')
        normalized=_normalize('detail',detail,root+'/')
        card=normalized.get('item') or {}
        if (not normalized.get('ok') or card.get('id')!=canonical or not _title_compatible(expected_title,card.get('title') or '')
                or (canonical.startswith('pc:steam:') and int(card.get('store_appid') or 0)!=appid)):
            raise RuntimeError(tr('La fiche ne correspond plus à ce jeu ; refaire la recherche', 'The page no longer matches this game; search again'))
        config={'id':'gsh-store-'+hashlib.sha256(root.encode()).hexdigest()[:20],
                'name':'GameSourceHub · Store à la demande','type':'gsh-store','url':root+'/api/discovery/bootstrap','enabled':True}
        provider=DiscoveryStoreProvider(config,app.catalog)
        seed={'provider':provider.id,'manifest_schema':'gamesourcehub-index-v1','canonical_game_id':canonical}
        rows=release_list(provider,{'id':canonical,'title':card['title']},[seed],verified_capabilities=(root,caps))
        if not rows or any(not known_identity(row.get('source_identity')) for row in rows):
            raise RuntimeError(tr('Aucune version de provenance vérifiée disponible ; actualiser le catalogue', 'No version of verified origin available; refresh the Store'))
        return commit_selection(app,config,card,rows,fingerprint,lambda:configuration_fingerprint(app),provider,attach=(existing or {}).get('id'))
    except StoreDownloadError as exc:
        return {'ok':False,'error':str(exc),'code':exc.code,'retryable':exc.retryable,'refreshRequired':exc.refresh_required}
    except Exception as exc:return {'ok':False,'error':redact_text(exc)[:400]}
    finally:lock.release()
