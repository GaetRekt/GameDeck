"""QR session for a download method that needs a human.

Two routes, chosen by the backend from the method it lists itself:
- the link is one GameSourceHub announces it can present (a shortener or a container behind a CAPTCHA): the phone
  shows the CAPTCHA, GameDeck relays the touches, GameSourceHub continues the resolution and returns the targets;
- otherwise: the hoster pages go out to the phone and the direct links come back.
"""
import threading

from ..core import phone_links
from ..core.redaction import redact_text
from ..core.i18n import tr

CAPTCHA_HINT = ('Scanner avec le téléphone (même réseau Wi-Fi), répondre au CAPTCHA en touchant l’image : GameDeck récupère ensuite le lien.',
                'Scan with your phone (same Wi-Fi network), answer the CAPTCHA by touching the image: GameDeck then gets the link.')
CONSOLE_HINT = ('Scanner avec le téléphone (même réseau Wi-Fi) : la page de l’hébergeur s’y affiche en image, la toucher comme la page elle-même. GameDeck prend le lien dès que le téléchargement démarre.',
                'Scan with your phone (same Wi-Fi network): the host page shows there as an image, touch it as you would the page itself. GameDeck takes the link as soon as the download starts.')
LINKS_HINT = ('Scanner avec le téléphone (même réseau Wi-Fi), ouvrir les pages de l’hébergeur, puis renvoyer les liens directs.',
              'Scan with your phone (same Wi-Fi network), open the host pages, then send back the direct links.')


def challenge_for(app, provider_id, variant_id, variant):
    """A CAPTCHA relay when every file of the method sits behind a link GameSourceHub announces it can present."""
    from ..core.phone_challenge import PhoneChallenge
    from ..core.secure_fetch import fetch_json_request
    from ..providers import gsh_human_challenge as human
    from ..providers.manager_shared import GSH_CLIENT_HEADERS
    provider = getattr(app.providers, 'providers', {}).get(provider_id)
    steps = human.plan(variant)
    if not steps or provider is None or not hasattr(provider, '_gsh_resolver_endpoints'):
        return None
    client = human.client_for(provider, variant, lambda url: fetch_json_request(url, headers=GSH_CLIENT_HEADERS, timeout=8, max_bytes=256 * 1024)[0], fetch_json_request)
    if client is None:
        return None
    listed = variant.get('requires_resolved_file_listing') is True
    return PhoneChallenge(client, steps, lambda doc, name: human.parts_from(doc, variant, '' if listed else name),
                          lambda parts: phone_links.hold_parts(provider_id, variant_id, parts), manual=links_route(provider_id, variant_id, variant))


def console_route(provider_id, variant_id, variant, others=()):
    """The hoster page shown from the console's own browser and operated from the phone, when that browser is there."""
    from ..core.console_browser import ConsoleBrowser
    from ..core.console_challenge import INTRO, ConsoleChallengeClient, page_steps, parts_from
    from ..core.phone_challenge import PhoneChallenge
    from ..core.direct_hoster import can_resolve_known_hoster
    # « Autre hébergeur » goes round the pages that need a person. A hoster GameDeck has its own flow for is a method
    # of its own in the list, installed without anyone; its link taken from a browser would also lack what that flow adds.
    groups = [(name, pages[:1] + [url for url in pages[1:] if not can_resolve_known_hoster(url)]) for name, pages in phone_links.form_groups(variant, others)]
    from ..providers.gsh_link_access import passwords
    known = passwords(variant)
    for other in others or ():
        known.update(passwords(other))
    steps = page_steps(groups, known)
    if not steps or not ConsoleBrowser(()).available:
        return None
    several = len(steps) > 1  # A single file is often named after its hoster page only: the page's own name is better.
    return PhoneChallenge(ConsoleChallengeClient(), steps, lambda doc, name: parts_from(doc, name if several else '', expected=name),
                          lambda parts: phone_links.hold_parts(provider_id, variant_id, parts),
                          manual=links_route(provider_id, variant_id, variant, others), intro=INTRO, begin=tr('Afficher la page', 'Show the page'))


def links_route(provider_id, variant_id, variant, others=()):
    """(phone page, callback) of the plain route: the hoster pages out — those of the release's other hosters too — the direct links back."""
    names = [name for name, _ in phone_links.files(variant)]
    return phone_links.form(variant, others), lambda text: phone_links.receive(provider_id, variant_id, text, names if len(names) > 1 else ())


def close(app):
    """Free GameSourceHub's single human session as soon as the QR window goes away."""
    challenge, app._phone_challenge = getattr(app, '_phone_challenge', None), None
    if challenge is not None:
        threading.Thread(target=challenge.close, name='gamedeck-captcha-cancel', daemon=True).start()


def step(app, values):
    """One action on the open session from the console itself (the pad variant): same relay as the phone page."""
    import json
    challenge = getattr(app, '_phone_challenge', None)
    if challenge is None or not isinstance(values, dict):
        return {'ok': False, 'error': tr('Session fermée : rouvrir « QR téléphone ».', 'Session closed: reopen “Phone QR”.')}
    allowed = {key: values[key] for key in ('action', 'tap.x', 'tap.y', 'mode') if isinstance(values.get(key), (str, int)) and not isinstance(values.get(key), bool)}
    if str(allowed.get('action') or '') not in ('', 'begin', 'refresh', 'restart', 'other', 'up', 'down', 'plain', 'password'):
        return {'ok': False, 'error': tr('Action inconnue', 'Unknown action')}
    try:
        reply = challenge.submit(json.dumps(allowed))
    except Exception as exc:
        return {'ok': False, 'error': redact_text(exc)}
    form = challenge.form
    image = form.get('image') if isinstance(form.get('image'), dict) else None
    offered = {row[0] for row in form.get('actions') or [] if isinstance(row, (list, tuple)) and row}
    return {'ok': True, 'reply': reply, 'form': {'intro': str(form.get('intro') or '')[:600], 'image': image, 'other': 'other' in offered, 'scroll': 'down' in offered, 'plain': 'plain' in offered, 'password': 'password' in offered,
                                                 'by_hand': bool(getattr(challenge, 'by_hand', False))}}


def start(app, provider_id, variant_id, variant, build=challenge_for, others=()):
    if any(not isinstance(value, str) or not value or len(value) > 512 for value in (provider_id, variant_id)):
        return {'ok': False, 'error': tr('Méthode invalide', 'Invalid method')}
    if not isinstance(variant, dict) or str(variant.get('id') or '') != variant_id:
        return {'ok': False, 'error': tr('Méthode introuvable : actualiser les méthodes, puis réessayer.', 'Method not found: refresh the methods, then try again.')}
    close(app)
    try:
        from ..core.container_pages import opened
        variant = opened(variant)  # a container of links: the pages of its mirrors, not its own
        challenge = build(app, provider_id, variant_id, variant)
        if challenge is not None:
            if others and getattr(challenge, 'manual', None) is not None:
                challenge.manual = links_route(provider_id, variant_id, variant, others)
            if hasattr(challenge, 'fallback'):  # GameSourceHub's presenter first; the console's own browser if it cannot show this page.
                challenge.fallback = lambda: console_route(provider_id, variant_id, variant, others)
            app._phone_challenge = challenge
            started = app.pairing.start('download_captcha', tr('CAPTCHA du lien', 'Link CAPTCHA'), '', challenge.submit, ttl=900, form=challenge.form)
            return {**started, 'kind': 'captcha', 'hint': tr(*CAPTCHA_HINT)}
        challenge = console_route(provider_id, variant_id, variant, others)
        if challenge is not None:
            app._phone_challenge = challenge
            started = app.pairing.start('download_captcha', tr('Page de l’hébergeur', 'Host page'), '', challenge.submit, ttl=900, form=challenge.form)
            return {**started, 'kind': 'captcha', 'hint': tr(*CONSOLE_HINT)}
        spec, receive = links_route(provider_id, variant_id, variant, others)
        started = app.pairing.start('download_links', tr('Liens de téléchargement', 'Download links'), 'https://…', receive, ttl=int(phone_links.TTL), form=spec)
        return {**started, 'kind': 'links', 'hint': tr(*LINKS_HINT)}
    except Exception as exc:
        return {'ok': False, 'error': redact_text(exc)}
