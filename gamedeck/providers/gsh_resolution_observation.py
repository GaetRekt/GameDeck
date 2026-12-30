"""Public, bounded resolver facts: no URLs, cookies or arbitrary remote messages."""
from ..core.runtime_metrics import count,span
from .gsh_public_step import public_step
from .gsh_http_lifecycle import resolver_scope
from ..core.gsh_api_diagnostics import traced_fetch
from ..core.i18n import tr

BROWSER_REASONS={
    'destination_not_exposed':('Le navigateur automatique n’a pas obtenu le lien final.', 'The automatic browser did not get the final link.'),
    'browser_disabled':('Le navigateur automatique est désactivé côté GameSourceHub.', 'The automatic browser is disabled on the GameSourceHub side.'),
    'challenge_detected':('Le site présente une protection qui nécessite une intervention.', 'The site shows a protection that needs someone to step in.'),
    'authentication_required':('Une connexion au site est requise.', 'Signing in to the site is required.'),
    'password_required':('Un mot de passe est requis pour ce lien.', 'A password is required for this link.'),
    'browser_action_required':('Une étape navigateur reste à automatiser pour cette méthode.', 'A browser step is still to be automated for this method.'),
}


def required_interaction(doc):
    value=doc.get('interaction')
    return isinstance(value,dict) and value.get('required') is True


def browser_observation(doc):
    value=doc.get('interaction')
    reason=value.get('reason') if required_interaction(doc) else None
    if not isinstance(reason,str) or reason not in BROWSER_REASONS:return '', ''
    count('gsh.browser.'+reason)
    return reason,tr(*BROWSER_REASONS[reason])


def resolver_fetch(fetch,url,provider=None,**kwargs):
    if provider is not None:kwargs['cancel_scope']=resolver_scope(provider)
    name='gsh.runtime_http' if kwargs.get('method')=='POST' else 'gsh.runtime_capabilities'
    with span(name):return traced_fetch(fetch,url,phase='resolver' if kwargs.get('method')=='POST' else 'capabilities',**kwargs)


# Reviewed public statuses, never arbitrary provider strings or destination identities.
_BROWSER_STATUSES = frozenset({
    'unresolved', 'browser_unavailable', 'resolved_browser', 'browser_challenge',
    'not_found', 'resolved_dom', 'resolved_http_step', 'resolved_source',
    'interactive_required', 'browser_error',
})


def public_browser_progress(doc):
    """Observe the relay separately from final file readiness; never change the verdict."""
    _public_step_diagnostic(doc)
    status = doc.get('browser_status')
    if type(status) is str and status in _BROWSER_STATUSES:
        count('gsh.browser.status.' + status)
    steps = doc.get('browser_public_steps')
    if type(steps) is int and 0 <= steps <= 8:
        count('gsh.browser.public_steps', steps)
        count('gsh.browser.public_step_reports')


def _public_step_diagnostic(doc):
    result, status = public_step(doc)
    if result:
        count('gsh.browser.public_result.' + result)
        if status is not None:count('gsh.browser.public_http.' + str(status // 100) + 'xx')
