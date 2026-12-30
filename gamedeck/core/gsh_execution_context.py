"""Bounded declared execution facts; never recipes, paths or payload certification."""
import re


def scope_supported(caps):
    return (isinstance(caps,dict) and type(caps.get('executionContextContractVersion')) is int
            and caps['executionContextContractVersion']==1 and caps.get('clientDomainFiltering') is True
            and caps.get('clientDomainParameter')=='client_domain'
            and isinstance(caps.get('clientDomainValues'),list) and 'gamedeck' in caps['clientDomainValues'])


def project_execution(document):
    if not isinstance(document,dict) or 'executionContext' not in document:return {}
    raw=document['executionContext']
    if not isinstance(raw,dict) or type(raw.get('contractVersion')) is not int or raw['contractVersion']!=1:
        return {'execution_context':{'contract_version':0,'family':'unknown','invalid':True}}
    out={'contract_version':1,'family':raw.get('family') if raw.get('family') in ('pc','console','mixed','unknown') else 'unknown',
         'payload_verified':raw.get('payloadVerified') is True,'linux_launch_validated':raw.get('linuxLaunchValidated') is True}
    if raw.get('recommendedClient') in ('gamedeck','romdeck'):out['recommended_client']=raw['recommendedClient']
    if isinstance(raw.get('revision'),str) and re.fullmatch('[a-f0-9]{24}',raw['revision']):out['revision']=raw['revision']
    for name,key in (('pcReleaseCount','pc_release_count'),('consoleReleaseCount','console_release_count'),('unknownReleaseCount','unknown_release_count')):
        if type(raw.get(name)) is int and 0<=raw[name]<=100000:out[key]=raw[name]
    runtime=raw.get('runtime') if isinstance(raw.get('runtime'),dict) else {}
    kinds=('windows_application','linux_native','macos_application','console_emulator','unknown')
    if runtime.get('kind') in kinds:out['runtime_kind']=runtime['kind']
    if type(runtime.get('requiresEmulator')) is bool:out['requires_emulator']=runtime['requiresEmulator']
    if isinstance(runtime.get('emulator'),str) and re.fullmatch('[a-z0-9_-]{1,40}',runtime['emulator']):out['emulator']=runtime['emulator']
    return {'execution_context':out}


def valid_selection_context(raw):
    if not isinstance(raw,dict):return False
    base={'canonical_game_id','catalog_revision'};keys=set(raw)
    if not (base<=keys and keys<=base|{'source_id','client_domain','execution_revision'}):return False
    if not isinstance(raw.get('canonical_game_id'),str) or not re.fullmatch('[a-f0-9]{24}',str(raw.get('catalog_revision') or '')):return False
    execution=keys&{'client_domain','execution_revision'}
    return not execution or (execution=={'client_domain','execution_revision'} and raw['client_domain']=='gamedeck'
                             and isinstance(raw['execution_revision'],str) and re.fullmatch('[a-f0-9]{24}',raw['execution_revision']) is not None)


def context_matches_execution(raw, proof):
    if not valid_selection_context(raw):return False
    proof=proof if isinstance(proof,dict) else {}
    return all(raw.get(k)==proof.get(k) for k in ('client_domain','execution_revision'))


def _checked(kind,value,depth=0):
    # At module level — nested in `valid_pc_result` and naming itself, it was a reference cycle per call.
    if depth>8:return False
    if isinstance(value,list):return all(_checked(kind,row,depth+1) for row in value[:100])
    if not isinstance(value,dict):return True
    if 'title' in value and ('artwork' in value or (kind=='releases' and 'release_id' in value)):
        info=value.get('execution_context')
        if not isinstance(info,dict) or info.get('contract_version')!=1:return False   # A context that is not an object raised instead of being refused
        if kind=='releases':
            if info.get('family')!='pc' or info.get('recommended_client')!='gamedeck' or not info.get('revision'):return False
        elif not isinstance(info.get('pc_release_count'),int) or info['pc_release_count']<=0:return False
    return all(_checked(kind,value[key],depth+1) for key in ('items','item','sections','presentation') if key in value)


def valid_pc_result(kind,result):
    return True if not result.get('ok') else _checked(kind,result)
