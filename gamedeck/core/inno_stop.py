"""Explicit stop without deleting the installer, destination or prefix."""
from .i18n import tr


def stop_installer(pipe, jid):
    job = pipe.get(jid, False) or {}
    if job.get('install_kind') != 'inno' or job.get('status') != 'installing':
        return {'ok': False, 'error': tr('Aucun installeur Inno actif pour ce transfert', 'No Inno installer running for this transfer')}
    result = pipe._cancel_inno(jid)
    if not result.get('ok'):
        return result
    pipe._trace_install(jid, 'inno-stop', 'Installeur arrêté ; fichiers et préfixe conservés')
    return {'ok': True, 'job': pipe.get(jid, False), 'files_preserved': True}
