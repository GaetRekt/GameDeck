"""Explicit provider-to-client handoff, never a ready payload or a new URL."""
from ..core.direct_hoster import can_resolve_known_hoster

_EXPECTED = {'allowed': True, 'providerReady': False, 'payloadVerified': False,
             'networkValidationRequired': True, 'clientCapabilityMustBeChecked': True}


def _handoff(doc, original_url):
    """The hub leaves this exact, already selected address to the client, for a hoster GameDeck has a flow for."""
    handoff = doc.get('clientResolution')
    return (isinstance(handoff, dict) and doc.get('download_ready') is False
            and handoff.get('capabilityOwner') == 'client' and handoff.get('originalUrl') == original_url
            and all(handoff.get(key) is value for key, value in _EXPECTED.items())
            and can_resolve_known_hoster(original_url))


def can_delegate(doc, original_url):
    """Only the already selected, locally supported public hoster can be retried.

    Call after check_verdict has rejected conflicting, incomplete or interactive
    responses. No remote headers, cookies, targets or error text are carried over.
    """
    return (doc.get('code') == 'client_resolution_required' and doc.get('download_readiness') == 'resolver'
            and not doc.get('challenge') and not doc.get('download_options') and _handoff(doc, original_url))


def own_flow_after_interaction(doc, original_url):
    """The hub met a human step with its own browser and still leaves this exact address to the client's capability.

    GameDeck's flow for that hoster may then be tried: it answers no challenge, and fails as such when one is really
    there. Measured with 1fichier: « interactive_required » from the hub, while the console is
    served a plain page with a wait and a form. The hub lists its other options in the same answer: they do not
    change what the client may try for the address it selected.
    """
    return doc.get('code') == 'interactive_required' and _handoff(doc, original_url)
