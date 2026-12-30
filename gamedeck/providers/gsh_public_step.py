"""Strict projection of GameSourceHub's public relay facts, never a file-readiness verdict."""
from ..core.i18n import tr
RESULTS = {
    'not_attempted': ('Aucune tentative sur le relais public.', 'No attempt on the public relay.'),
    'invalid_step': ('Étape de relais non reconnue.', 'Relay step not recognised.'),
    'non_redirect_response': ('Le relais n’a pas renvoyé de redirection.', 'The relay did not send back a redirect.'),
    'missing_location': ('Le relais n’a pas fourni de destination.', 'The relay gave no destination.'),
    'invalid_destination': ('La destination du relais est invalide.', 'The relay destination is invalid.'),
    'destination_not_allowed': ('La destination du relais n’est pas autorisée par GameSourceHub.', 'The relay destination is not allowed by GameSourceHub.'),
    'timeout': ('Le relais public a dépassé son délai.', 'The public relay timed out.'),
    'transport_error': ('La connexion au relais public a échoué.', 'The connection to the public relay failed.'),
    'resolved': ('Le relais public a été résolu ; le fichier final reste à vérifier.', 'The public relay was resolved; the final file is still to be checked.'),
}


def public_step(doc):
    version, result = doc.get('browser_public_step_contract_version'), doc.get('browser_public_step_result')
    if type(version) is not int or version != 1 or type(result) is not str or result not in RESULTS:
        return '', None
    status = doc.get('browser_public_step_http_status')
    return result, status if type(status) is int and 100 <= status <= 599 else None


def public_step_detail(doc):
    result, status = public_step(doc)
    return (tr(*RESULTS[result]) + (f' (HTTP {status})' if status is not None else '')) if result else ''
