"""Bounded, single-flight launcher metadata outside game mutation locks."""
from collections import OrderedDict
from copy import deepcopy
import hashlib,os,threading,time
from . import gsh_discovery as discovery
from .community_registry_projection import project
from .secure_fetch import fetch_json
from .runtime_metrics import count, span
from ..providers.manager_shared import GSH_CLIENT_HEADERS
from .i18n import tr

_LOCK=threading.Lock();_CACHE=OrderedDict();_FLIGHTS={}


def listing(app, force=False):
    if type(force) is not bool:return {'ok':False,'items':[],'error':tr('Actualisation des clients refusée.', 'Invalid client refresh.')}
    caps=discovery.query_discovery(app,'capabilities')
    if not caps.get('ok') or caps.get('communityLaunchersCatalogSupported') is not True or caps.get('communityLaunchersContractVersion')!=1:
        return {'ok':False,'items':[],'error':tr('Le catalogue en ligne n’ajoute rien à cette liste pour l’instant.', 'The online catalog adds nothing to this list right now.')}
    token=os.environ.get('GAMEDECK_GSH_DISCOVERY_TOKEN','').strip();digest=hashlib.sha256(token.encode()).hexdigest()
    route=discovery._known_route(discovery.discovery_candidates(app),digest)
    if not route:return {'ok':False,'items':[],'error':tr('Le catalogue en ligne n’ajoute rien à cette liste pour l’instant.', 'The online catalog adds nothing to this list right now.')}
    root=route[0];key=(root,digest);owner=False
    with _LOCK:
        cached=_CACHE.get(key)
        if cached and not force and time.monotonic()-cached[0]<300:
            count('gsh.launchers.cache_hit');_CACHE.move_to_end(key);return deepcopy(cached[1])
        flight=_FLIGHTS.get(key)
        if flight is None:
            if force:_CACHE.pop(key,None)  # Only the verified source/auth snapshot explicitly refreshed.
            flight=threading.Event();_FLIGHTS[key]=flight;owner=True
    if not owner:
        count('gsh.launchers.coalesced')
        if flight.wait(8):
            with _LOCK:
                cached=_CACHE.get(key)
                if cached and time.monotonic()-cached[0]<300:return deepcopy(cached[1])
        return {'ok':False,'items':[],'error':tr('Le catalogue en ligne n’ajoute rien à cette liste pour l’instant.', 'The online catalog adds nothing to this list right now.')}
    try:
        headers={**GSH_CLIENT_HEADERS,'Accept':'application/json'}
        if token:headers['Authorization']='Bearer '+token
        with span('gsh.launchers.http'):
            doc,_=fetch_json(root+'/api/launchers/v1/catalog?limit=60&offset=0',headers=headers,timeout=7,max_bytes=512*1024)
        result=project(doc)
        with _LOCK:
            _CACHE[key]=(time.monotonic(),result);_CACHE.move_to_end(key)
            while len(_CACHE)>8:_CACHE.popitem(last=False)
        return deepcopy(result)
    except Exception:
        return {'ok':False,'items':[],'error':tr('Le catalogue en ligne n’ajoute rien à cette liste pour l’instant.', 'The online catalog adds nothing to this list right now.')}
    finally:
        with _LOCK:_FLIGHTS.pop(key,None);flight.set()
