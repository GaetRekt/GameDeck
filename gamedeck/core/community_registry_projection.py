"""Display-only launcher/base identities; no remote artifact or command is executable."""
import re
from .community_profiles import profile_by_id
from .community_input_metadata import project_input
from .i18n import tr


def text(value,size=160):
    return ''.join(c for c in value if ord(c)>=32 and ord(c)!=127)[:size] if isinstance(value,str) else ''


def project(document):
    if not isinstance(document,dict) or type(document.get('contract_version')) is not int or document['contract_version']!=1:
        raise ValueError(tr('Contrat launchers non reconnu', 'Launcher contract not recognised'))
    revision=document.get('catalog_revision')
    if not isinstance(revision,str) or not re.fullmatch('[a-f0-9]{24}',revision):raise ValueError(tr('Révision launchers invalide', 'Invalid launcher revision'))
    raw=document.get('items')
    if not isinstance(raw,list) or len(raw)>60 or document.get('next_offset') is not None:
        raise ValueError(tr('Liste launchers incomplète', 'Incomplete launcher list'))
    items=[];seen=set()
    for row in raw:
        if not isinstance(row,dict):continue
        ident=row.get('launcher_id');local_id={'warsaw-revamped':'warsaw'}.get(ident,ident);profile=profile_by_id(local_id)
        if not profile or row.get('profile_key')!=ident or ident in seen:continue
        seen.add(ident);bases=[];keys=set()
        for base in (row.get('base_game_refs') if isinstance(row.get('base_game_refs'),list) else [])[:32]:
            if not isinstance(base,dict):continue
            cid=base.get('canonical_game_id');cid=cid if isinstance(cid,str) and re.fullmatch(r'pc:(?:steam|igdb):[1-9][0-9]{0,11}',cid) else ''
            code=text(base.get('launcher_game_code'),40)
            if code and not re.fullmatch('[a-zA-Z0-9_-]{1,40}',code):code=''
            key=text(base.get('base_game_key'),100) or ident+':'+(code or cid)
            name=text(base.get('name'));key=key if re.fullmatch('[a-zA-Z0-9:_-]{1,100}',key) else ''
            if local_id=='cb-launcher' and code=='hmw' and name=='HorizonMW' and not cid:
                name='Call of Duty: Modern Warfare Remastered / HorizonMW'
            if not name or not key or key in keys:continue
            keys.add(key);bases.append({'key':key,'canonical_game_id':cid,'name':name,'game_code':code,
                'edition':text(base.get('edition')),'compatibility_verified':base.get('compatibility_verified') is True})
            input_meta=project_input(document.get('input_metadata_contract_version'),local_id,key,base.get('input_metadata'))
            if input_meta is not None:bases[-1]['input_metadata']=input_meta
        if local_id=='warsaw' and row.get('base_game_refs')==[]:
            bases=[{'key':'warsaw:bf4','canonical_game_id':'','name':'Battlefield 4','game_code':'bf4','edition':'','compatibility_verified':False,'identity_origin':'audited_local_base_relation'}]
        requirements=row.get('requirements') if isinstance(row.get('requirements'),dict) else {}
        release=row.get('release') if isinstance(row.get('release'),dict) else {}
        items.append({'id':local_id,'registry_id':ident,'base_games':bases,'client_version':text(release.get('version'),80),
            'account_required':requirements.get('account_required') if type(requirements.get('account_required')) is bool else None,
            'registry_revision':revision,'base_game_refs_complete':row.get('base_game_refs_complete') is True})
    return {'ok':True,'contract_version':1,'catalog_revision':revision,'items':items}
