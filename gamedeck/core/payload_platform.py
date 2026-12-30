"""Reject only an explicitly macOS-only payload on this Linux plugin."""
from .i18n import tr
MACOS={'macos','mac os','mac os x','osx','os x','darwin','mac'}
def payload_platform_error(item):
    context=item.get('execution_context') or {}
    if isinstance(context,dict) and context and (context.get('contract_version')!=1 or context.get('recommended_client')!='gamedeck' or context.get('family')!='pc' or context.get('requires_emulator') is True):
        return {'ok':False,'code':'unsupported_execution_context','selection_rejected':True,
                'error':tr('Cette édition console ou ce runtime non qualifié ne peut pas être installé par le Catalogue. Choisir une édition Windows/Linux vérifiée.', 'The Catalog cannot install this console edition or unqualified runtime. Choose a checked Windows/Linux edition.')}
    values=item.get('payload_platforms')
    if not isinstance(values,list) or not values:return None
    if not all(isinstance(value,str) and value.strip().casefold() in MACOS for value in values):return None
    return {'ok':False,'code':'unsupported_payload_platform','selection_rejected':True,
            'error':tr('Cette version est réservée à macOS et ne peut pas être installée sous Linux. Choisir une édition Windows ou Linux.', 'This version is for macOS only and cannot be installed on Linux. Choose a Windows or Linux edition.')}
