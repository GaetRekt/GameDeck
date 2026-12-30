"""Authoritative resolver verdicts and required groups, without executing remote recipes."""
import math
from .gsh_public_step import public_step_detail
from .gsh_download_selection import selection_blocked
from .gsh_resolution_observation import required_interaction,browser_observation
import time
from email.utils import parsedate_to_datetime
from ..core.i18n import tr


class ResolutionError(RuntimeError):
    def __init__(self, message, code='', retryable=None, retry_after=0, authoritative=False):
        super().__init__(message)
        self.code, self.retryable, self.retry_after = code, retryable, retry_after
        self.authoritative = authoritative


def retry_seconds(value):
    if value is None or isinstance(value, bool):return 0
    try:n = float(value)
    except (TypeError, ValueError):
        try:n = parsedate_to_datetime(str(value)).timestamp() - time.time()
        except (TypeError, ValueError, OverflowError):return 0
    return max(0, math.ceil(n)) if math.isfinite(n) else 0


def delay(doc):
    return retry_seconds(doc.get('retry_after') if doc.get('retry_after') is not None else doc.get('retry_after_seconds'))


def failure(doc, code):
    messages = {'conflicting_download_metadata':tr('Métadonnées de téléchargement contradictoires : sélection bloquée. Actualiser cette version ou choisir une autre option.', 'Conflicting download metadata: selection blocked. Refresh this version or choose another option.'),
                'incomplete_listing':tr('Liste de fichiers incomplète : installation refusée. Réessayer ou choisir une autre source.', 'Incomplete file list: install refused. Try again or choose another source.'),
                'interactive_required':tr('Action requise dans le navigateur : rouvrir l’installation et utiliser « QR téléphone » sur cette méthode, ou choisir une autre méthode.', 'User action required in the browser: reopen the install and use “Phone QR” on this method, or choose another method.'),
                'upstream_timeout':tr('Délai ou budget de résolution dépassé ; aucun fichier prêt. Réessayer ou choisir une autre source.', 'Resolution time or budget exceeded; no file ready. Try again or choose another source.'),
                'rate_limited':tr('Le catalogue en ligne ou l’hébergeur est occupé et ralentit les demandes.', 'The online catalog or the host is busy and slows the requests down.'),
                'link_expired':tr('Le lien est absent ou expiré ; relancer sa résolution ou choisir une autre méthode.', 'The link is missing or expired; start its resolution again or choose another method.'),
                'not_ready':tr('Le fichier n’est pas prêt chez l’hébergeur ; aucun téléchargement démarré.', 'The file is not ready at the host; no download started.'),
                'client_resolution_required':tr('Le catalogue en ligne n’a pas obtenu le fichier, et le Catalogue non plus pour cette tentative. Si la page de l’hébergeur demande une personne, rouvrir l’installation et utiliser « QR téléphone » sur cette méthode ; sinon choisir une autre méthode ou réessayer. Aucun téléchargement démarré.', 'The online catalog did not get the file, and neither did the Catalog for this attempt. If the host page asks for a person, reopen the install and use “Phone QR” on this method; otherwise choose another method or try again. No download started.')}
    wait = delay(doc)
    retryable = doc.get('retryable') if isinstance(doc.get('retryable'), bool) else None
    message = messages.get(code, messages['not_ready'])
    if code in {'not_ready','link_expired'} and doc.get('reason') == 'link_unavailable':
        message=tr('L’hébergeur indique que ce lien n’est plus disponible ; choisir une autre méthode ou version.', 'The host says this link is no longer available; choose another method or version.')
    if code in {'not_ready','interactive_required'}:
        # Only known public facts, never arbitrary server text, URLs or credentials.
        detail={'password_protected':tr('Fichier protégé par mot de passe.', 'Password-protected file.'),
                'download_not_allowed':tr('Téléchargement refusé par l’hébergeur pour ce fichier.', 'Download refused by the host for this file.')}.get(str(doc.get('reason') or '')[:64].casefold(),'')
        http=str(doc.get('http_status') or '')
        if not detail and code=='not_ready' and http in {'404','410'}:detail=tr(f'Fichier indiqué indisponible par l’hébergeur (HTTP {http}).', f'File reported unavailable by the host (HTTP {http}).')
        if detail:message+=' '+detail
    if wait and retryable is not False:message+=tr(f' Réessayer dans {wait} s.', f' Try again in {wait} s.')
    reason,detail=browser_observation(doc) if code=='interactive_required' else ('','')
    if detail:message+=' '+detail
    relay=public_step_detail(doc) if code in {'not_ready','interactive_required','upstream_timeout','link_expired'} else ''
    if relay:message+=' '+relay
    error=ResolutionError(message, code, retryable, wait, True)
    error.interaction_reason=reason
    return error


def needs_browser_action(doc):
    return bool(required_interaction(doc) or doc.get('interactive_required') or doc.get('requiresInteraction') or any(str(doc.get(k) or '').lower() in {'browser_required','interactive_required'} for k in ('code','status')))


def check_verdict(doc):
    if selection_blocked(doc):raise failure(doc,'conflicting_download_metadata')
    code = str(doc.get('code') or doc.get('status') or '').lower()
    if code == 'incomplete_listing' or doc.get('listing_complete') is False or doc.get('listing_truncated'):
        raise failure(doc, 'incomplete_listing')
    if needs_browser_action(doc):
        raise failure(doc, 'interactive_required')
    if code in {'upstream_timeout','rate_limited','link_expired'}:raise failure(doc, code)
    if code == 'client_resolution_required':raise failure(doc, code)
    if doc.get('download_ready') is False or (any(isinstance(t,dict) and t.get('aria2c_ready') for t in doc.get('targets') or []) and str(doc.get('download_readiness') or '').lower() in {'resolver','runtime','interactive','broken','unavailable'}):
        raise failure(doc, 'not_ready')


def required_targets(doc, selected):
    """None for legacy responses; otherwise one ordered list of mirror groups."""
    block = doc.get('download_options')
    if block is None:return None
    if not isinstance(block, dict) or not isinstance(block.get('options'), list) or len(block['options'])>128:raise failure(doc,'incomplete_listing')
    options = [o for o in block['options'][:128] if isinstance(o, dict)]
    options = [o for o in options if not selection_blocked(o) and not o.get('partial') and o.get('completeness') != 'partial'
               and not o.get('missing_parts') and o.get('readiness') not in {'unavailable','interactive','broken'}]
    wanted = str(selected.get('gsh_option_id') or '')
    exact = [o for o in options if str(o.get('id') or o.get('option_id') or '') == wanted] if wanted else []
    if wanted and not exact and block.get('runtime_targets') is not True:raise failure(doc,'incomplete_listing')
    package = str(selected.get('package_type') or '')
    compatible = lambda o: not package or package == 'unknown' or str(o.get('package_type') or (o['package'].get('package_type') if isinstance(o.get('package'),dict) else '') or package) == package
    options = [o for o in (exact or options) if compatible(o)]
    best = [o for o in options if str(o.get('id') or o.get('option_id') or '') == str(block.get('best_option_id') or '')]
    if len(best) == 1:options = best
    if len(options) != 1:raise failure(doc, 'incomplete_listing')
    option = options[0]
    groups = option.get('groups') or option.get('parts') or option.get('required_parts')
    if not isinstance(groups, list) or not groups or len(groups)>256:raise failure(doc, 'incomplete_listing')
    lookup = {str(t.get('uri_id')):t for t in doc.get('targets') or [] if isinstance(t, dict) and t.get('uri_id')}
    if len(lookup)!=sum(1 for t in doc.get('targets') or [] if isinstance(t,dict) and t.get('uri_id')):raise failure(doc,'incomplete_listing')
    result = []
    for group in groups[:256]:
        if not isinstance(group, dict):raise failure(doc, 'incomplete_listing')
        if group.get('required') is False:continue
        if group.get('readiness') in {'unavailable','interactive','broken'}:raise failure(doc,'not_ready')
        if group.get('selection') not in (None,'one'):raise failure(doc,'incomplete_listing')
        if selection_blocked(group):raise failure(doc,'conflicting_download_metadata')
        refs = group.get('uri_ids') or group.get('mirror_uri_ids') or []
        if not isinstance(refs, list) or not refs:raise failure(doc, 'incomplete_listing')
        ready = [lookup[str(ref)] for ref in refs if str(ref) in lookup and target_ready(lookup[str(ref)])]
        if not ready:raise failure(doc, 'incomplete_listing')
        result.append(ready)
    if not result:raise failure(doc, 'incomplete_listing')
    return result


def target_ready(target):
    aria=target.get('aria2c') if isinstance(target.get('aria2c'),dict) else {}
    return not any(str(target.get(k) or '').lower() in {'unavailable','interactive','broken'} for k in ('readiness','download_readiness')) and not selection_blocked(target) and not needs_browser_action(target) and target.get('aria2c_ready') is True and aria.get('ready') is not False and target.get('download_ready') is not False and str(target.get('code') or target.get('status') or '').lower() not in {'upstream_timeout','incomplete_listing','interactive_required','broken','unavailable','rate_limited'}


def apply_package(item, selected):
    from .gamesourcehub_contract import PACKAGE_TEXT_KEYS, package_content_kind
    for key in PACKAGE_TEXT_KEYS:
        if isinstance(selected.get(key),str) and selected[key]:item[key]=selected[key][:256]
    if isinstance(selected.get('requires_existing_game'),bool):item['requires_existing_game']=selected['requires_existing_game']
    if item.get('package_type'):
        item['content_kind']=package_content_kind(item['package_type'])
        if item['package_type'] in {'repair','fix','crack'}:item.update(requires_existing_game=True,content_kind='update')
    return item
