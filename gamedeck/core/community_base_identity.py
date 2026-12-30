"""Resolve a registry base against current PC Discovery, without fuzzy identity guesses."""
import re,unicodedata
from .community_profiles import profile_by_id
from .community_registry import listing
from .gsh_discovery_client import query_pc_discovery
from .i18n import tr


def _name(value):
    value=str(value or '').casefold().replace('™','').replace('®','')
    value=unicodedata.normalize('NFKD',value).encode('ascii','ignore').decode()
    # Keep Roman and Arabic sequels distinct (MW2 2009 versus MWII 2022).
    return ' '.join(re.sub('[^a-z0-9]+',' ',value).split())


def resolve_base(app,launcher_id,base_key):
    if not isinstance(launcher_id,str) or not profile_by_id(launcher_id) or not isinstance(base_key,str) or len(base_key)>100:
        return {'ok':False,'error':tr('Client ou jeu non reconnu.', 'Launcher or game identity not recognised.')}
    registry=listing(app)
    if not registry.get('ok'):return {'ok':False,'error':tr('Registre des jeux indisponible. Réessayer.', 'Game registry unavailable. Try again.')}
    profile=next((row for row in registry.get('items') or [] if row.get('id')==launcher_id),{})
    base=next((row for row in profile.get('base_games') or [] if row.get('key')==base_key),None)
    if base is None:return {'ok':False,'error':tr('Jeu absent du registre actuel de ce launcher.', 'Game missing from the current registry of this launcher.')}
    title=str(base.get('name') or '').split(' / ',1)[0].replace('®','').replace('™','').strip()
    names={_name(title)}
    if launcher_id in ('plutonium','cb-launcher') and base.get('game_code') in ('iw5','mw3'):
        names.update((_name('Call of Duty: Modern Warfare 3'),_name('Call of Duty: Modern Warfare 3 (2011)')))
        title='Call of Duty: Modern Warfare 3'
    if launcher_id=='warsaw' and base.get('game_code')=='bf4':
        names.update((_name('Battlefield 4'),_name('Battlefield 4: Premium Edition')))
    try:result=query_pc_discovery(app,'games',{'search':title,'limit':36,'page':0,'sort':'relevance'})
    except Exception:return {'ok':False,'error':tr('Vérification des sources indisponible. Réessayer.', 'Source check unavailable. Try again.')}
    if not result.get('ok'):return {'ok':False,'error':tr('Vérification des sources refusée ou indisponible. Actualiser la source.', 'Source check refused or unavailable. Refresh the source.')}
    if result.get('has_more'):return {'ok':False,'error':tr('Trop de correspondances : identité à préciser dans le registre.', 'Too many matches: the identity must be narrowed in the registry.')}
    matches={}
    for card in result.get('items') or []:
        if not isinstance(card,dict) or _name(card.get('title')) not in names or card.get('identity_unreliable'):continue
        cid=card.get('id');facts=card.get('execution_context') or {};count=facts.get('pc_release_count')
        if (isinstance(cid,str) and re.fullmatch(r'pc:(?:steam|igdb):[1-9][0-9]{0,11}',cid)
                and facts.get('contract_version')==1 and facts.get('family') in ('pc','mixed')
                and type(count) is int and count>0):matches[cid]=card
    old=base.get('canonical_game_id')
    if old in matches:card=matches[old]
    elif len(matches)==1:card=next(iter(matches.values()))
    elif matches:return {'ok':False,'error':tr('Plusieurs éditions correspondent. Identité à préciser dans le registre.', 'Several editions match. The identity must be narrowed in the registry.')}
    else:return {'ok':False,'error':tr('Aucune version PC identifiée pour ce jeu dans la source actuelle.', 'No PC version identified for this game in the current source.')}
    return {'ok':True,'canonical_game_id':card['id'],'name':card['title'],
            'pc_release_count':card['execution_context']['pc_release_count'],
            'identity_origin':'current_pc_discovery_exact_title','compatibility_verified':False}
