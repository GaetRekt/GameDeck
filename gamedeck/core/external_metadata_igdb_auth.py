"""Credential parsing/diagnostics for Twitch app access used by IGDB."""
from __future__ import annotations

import json
import re
from .i18n import tr

MASK = "********"


def clean_credential(value, *, max_len=128):
    """Return a copy/paste-safe credential without changing case-sensitive data."""
    text = str(value or '').strip().strip('`"\'')
    if not text or text == MASK or len(text) > max_len:
        return ''
    if any(ch.isspace() or ord(ch) < 32 for ch in text):
        return ''
    if text.startswith('<') or text.endswith('>'):
        return ''
    return text


def valid_client_id(value):
    value = clean_credential(value, max_len=96)
    return bool(value and re.fullmatch(r'[A-Za-z0-9]{8,96}', value))


def valid_client_secret(value):
    value = clean_credential(value, max_len=160)
    return bool(value and re.fullmatch(r'[A-Za-z0-9]{8,160}', value))


def parse_credentials(text):
    """Accept JSON, labelled Twitch-console copy/paste, or ``id secret``."""
    raw = str(text or '').strip()
    try:
        doc = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        doc = None
    if isinstance(doc, dict):
        cid = doc.get('client_id') or doc.get('clientId') or doc.get('id') or ''
        secret = doc.get('client_secret') or doc.get('clientSecret') or doc.get('secret') or ''
        return clean_credential(cid, max_len=96), clean_credential(secret, max_len=160)

    labelled = {}
    for key, value in re.findall(
        r'(?im)^\s*(client\s*(?:id|secret))\s*[:=]\s*([^\s,;]+)\s*$', raw
    ):
        labelled[re.sub(r'\s+', '', key.casefold())] = value
    if labelled:
        return (
            clean_credential(labelled.get('clientid', ''), max_len=96),
            clean_credential(labelled.get('clientsecret', ''), max_len=160),
        )

    parts = [p for p in re.split(r'[\s,;]+', raw) if p]
    return (
        clean_credential(parts[0] if parts else '', max_len=96),
        clean_credential(parts[1] if len(parts) > 1 else '', max_len=160),
    )


def oauth_diagnostic(message):
    """Turn Twitch OAuth's terse errors into safe, actionable French guidance."""
    text = ' '.join(str(message or '').split())
    low = text.casefold()
    if 'invalid client secret' in low:
        return (
            tr("Twitch OAuth : Client Secret refusé. Copier le secret de la même application que le Client ID "
            "dans dev.twitch.tv/console › Applications › Manage. Après un clic sur « New Secret », l’ancien secret n’est plus valide.", 'Twitch OAuth: Client Secret refused. Copy the secret of the same application as the Client ID in dev.twitch.tv/console › Applications › Manage. If you clicked “New Secret”, the former secret is invalid.')
        )
    if 'invalid client' in low:
        return (
            tr("Twitch OAuth : Client ID inconnu/refusé. Copier le Client ID de dev.twitch.tv/console › Applications › Manage "
            "et utiliser le Client Secret de cette même application (sans < >, libellé ni espace ajouté).", 'Twitch OAuth: Client ID unknown/refused. Copy the Client ID from dev.twitch.tv/console › Applications › Manage and use the Client Secret of that same application (without < >, label or added space).')
        )
    return text
