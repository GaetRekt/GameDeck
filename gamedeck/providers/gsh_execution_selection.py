"""Pin declared PC scope from summary to the authoritative unit preflight."""
from ..core.gsh_execution_context import project_execution
from .gamesourcehub_download_http import StoreDownloadError
from ..core.i18n import tr


def require_pc_release(document, revision=None):
    info=project_execution(document).get('execution_context') or {}
    if (info.get('contract_version')!=1 or info.get('recommended_client')!='gamedeck'
            or info.get('family')!='pc' or not info.get('revision') or info.get('requires_emulator') is True
            or info.get('runtime_kind') not in ('windows_application','linux_native','macos_application')
            or info.get('requires_emulator') is not False or (revision is not None and info['revision']!=revision)):
        raise StoreDownloadError(tr('La plateforme ou l’édition de cette version a changé ; actualiser les versions.', 'The platform or edition of this version changed; refresh the versions.'),
                                 'execution_context_mismatch',retryable=False,refresh_required=True)
    return info


def validate_unit_execution(hint, document):
    context=hint.get('_gsh_list_context') or {}
    if context.get('client_domain')=='gamedeck':require_pc_release(document,context.get('execution_revision'))
    elif 'executionContext' in document:require_pc_release(document)
    elif (hint.get('execution_context') or {}).get('recommended_client')=='romdeck':require_pc_release(document)
