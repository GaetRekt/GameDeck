"""Client side of GameSourceHub's human-challenge contract, version 1 (GameSourceHub 0.1.295+).

A link shortener or a link container sometimes stands behind a CAPTCHA. GameSourceHub can open that one page in
its own browser, hand out a picture of the CAPTCHA widget only, apply the pointer actions a person sends, and —
once the provider accepted the answer — continue the public resolution itself. GameDeck never solves anything:
it relays what the user does (on a phone, through the QR session) and receives the resolved targets.

The session id and its lease are capabilities: memory only, never logged, never shown, never sent to the phone.
Only the published identifiers of the chosen method are sent; never a URL.
"""
import json
import re
import urllib.error
import urllib.parse
import uuid
from ..core.i18n import tr

CONTRACT = 1
ACTIONS = ('start', 'frame', 'input', 'resume', 'cancel')
TYPES = {'zovo', 'filecrypt'}
CONTEXT_KEYS = ('canonical_game_id', 'release_id', 'option_id', 'uri_id', 'catalog_revision', 'source_id', 'execution_revision')
CLIENT_INSTANCE = str(uuid.uuid4())  # One random identity per plugin run, as the contract asks.
MAX_REPLY = 4 * 1024 * 1024
MESSAGES = {
    'human_session_busy': ('GameSourceHub traite déjà un CAPTCHA pour quelqu’un : réessayer dans une minute.', 'GameSourceHub is already handling a CAPTCHA for someone: try again in a minute.'),
    'human_action_busy': ('Action précédente encore en cours : patienter une seconde, puis recommencer.', 'Previous action still in progress: wait a second, then start again.'),
    'human_session_expired': ('Temps écoulé (trois minutes par CAPTCHA) : recommencer.', 'Time is up (three minutes per CAPTCHA): start again.'),
    'human_session_not_found': ('Session terminée côté GameSourceHub : recommencer.', 'Session ended on the GameSourceHub side: start again.'),
    'human_frame_stale': ('L’image a changé entre-temps : voici la nouvelle.', 'The image changed in the meantime: here is the new one.'),
    'human_frame_required': ('Image pas encore prête : actualiser.', 'Image not ready yet: refresh.'),
    'human_source_unsupported': ('Ce lien n’est pas un lien que GameSourceHub sait présenter à un humain.', 'This link is not one GameSourceHub knows how to show to a person.'),
    'human_widget_unsupported': ('GameSourceHub n’a pas trouvé de CAPTCHA qu’il sache présenter sur cette page : choisir une autre méthode pour ce jeu.', 'GameSourceHub found no CAPTCHA it knows how to show on this page: choose another method for this game.'),
    'human_authentication_required': ('Cette page demande une connexion à un compte : GameDeck ne le fait pas.', 'This page asks to sign in to an account: GameDeck does not do that.'),
    'human_browser_origin_changed': ('La page a redirigé ailleurs : session fermée.', 'The page redirected elsewhere: session closed.'),
    'human_browser_unavailable': ('Le navigateur de GameSourceHub est indisponible pour le moment.', 'The GameSourceHub browser is unavailable for now.'),
    'human_service_unavailable': ('GameSourceHub est indisponible pour le moment.', 'GameSourceHub is unavailable for now.'),
    'human_context_changed': ('Le catalogue a changé pendant l’essai : actualiser les méthodes.', 'The catalogue changed during the attempt: refresh the methods.'),
    'human_option_uri_mismatch': ('La méthode ne correspond plus au catalogue : actualiser les méthodes.', 'The method no longer matches the catalogue: refresh the methods.'),
    'human_pointer_outside_widget': ('Toucher à l’intérieur de l’image.', 'Touch inside the image.'),
    'release_not_found': ('Cette version n’est plus publiée : actualiser les versions.', 'This version is no longer published: refresh the versions.'),
}


class HumanChallengeError(Exception):
    def __init__(self, code, status=0, refresh=False):
        self.code, self.status, self.refresh = str(code or 'human_service_unavailable')[:64], int(status or 0), bool(refresh)
        safe = re.sub(r'[^a-z0-9_]', '', self.code.lower())[:48]
        super().__init__(tr(*MESSAGES[self.code]) if self.code in MESSAGES else tr('GameSourceHub a refusé cette étape (' + safe + ').', 'GameSourceHub refused this step (' + safe + ').'))


def _text(value, limit=256):
    return value if isinstance(value, str) and 0 < len(value) <= limit else ''


def _uris(variant):
    """Volumes of a method: [(file name, [uri dict])], as the multipart resolver reads them."""
    rows = variant if isinstance(variant, dict) else {}
    volumes = [(str(part.get('filename') or '')[:255], [u for u in part.get('uris') or [] if isinstance(u, dict)])
               for part in rows.get('resolver_parts') or [] if isinstance(part, dict)]
    if not volumes:
        single = [u for u in rows.get('download_uris') or [] if isinstance(u, dict)]
        volumes = [(str(rows.get('filename') or '')[:255], single)] if single else []
    return volumes


def context(variant, uri):
    """The seven published identifiers GameSourceHub requires for one link, or None when one is missing."""
    proof = variant.get('_gsh_list_context') if isinstance(variant.get('_gsh_list_context'), dict) else {}
    values = {'canonical_game_id': _text(proof.get('canonical_game_id')) or _text(variant.get('canonical_game_id')),
              'release_id': _text(uri.get('release_id')) or _text(variant.get('release_id')),
              'option_id': _text(variant.get('gsh_option_id')), 'uri_id': _text(uri.get('uri_id')),
              'catalog_revision': _text(proof.get('catalog_revision')), 'source_id': _text(proof.get('source_id')),
              'execution_revision': _text(proof.get('execution_revision'))}
    return values if all(values.values()) else None


def eligible(uri):
    # `resolver_type` names what the link is (measured: 'zovo' even when the runtime resolver is 'aria2' for a torrent).
    kinds = {str(uri.get(key) or '').casefold() for key in ('resolver_type', 'runtime_resolver_type', 'resolver')}
    url = uri.get('url')
    return bool(kinds & TYPES) and isinstance(url, str) and url.casefold().startswith('https://')


def plan(variant):
    """One human step per volume: [(file name, context, uri)], or [] when the method is not entirely in scope.

    Every volume needs a link GameSourceHub can present (a Zovo shortlink or a FileCrypt container) and its
    published identifiers; otherwise the phone is shown the plain links page instead."""
    steps = []
    for name, uris in _uris(variant)[:12]:
        chosen = next(((context(variant, uri), uri) for uri in uris if eligible(uri) and context(variant, uri)), None)
        if chosen is None:
            return []
        steps.append((name, chosen[0], chosen[1]))
    return steps


def advertised(caps):
    """{action: path} when the service announces this exact contract, else None."""
    if not isinstance(caps, dict) or caps.get('humanChallengeSupported') is not True or caps.get('humanChallengeContractVersion') != CONTRACT:
        return None
    paths = caps.get('humanChallengePaths')
    headers = caps.get('humanChallengeHeaders')
    if not isinstance(paths, dict) or not isinstance(headers, dict):
        return None
    if headers != {'session': 'X-GSH-Human-Session', 'lease': 'X-GSH-Human-Lease', 'clientInstance': 'X-GSH-Client-Instance'}:
        return None
    out = {}
    for action in ACTIONS:
        path = paths.get(action)
        if not isinstance(path, str) or not re.fullmatch(r'/api/[A-Za-z0-9/_-]{1,160}', path):
            return None
        out[action] = path
    return out


class HumanChallengeClient:
    """The five calls of one service origin. `fetch(url, method=, payload=, headers=, timeout=, max_bytes=)` -> (doc, meta)."""

    def __init__(self, origin, paths, fetch, headers=None):
        self.origin, self.paths, self.fetch = origin.rstrip('/'), dict(paths), fetch
        self.headers = {**(headers or {}), 'X-GSH-Client-Instance': CLIENT_INSTANCE}
        self._secret = None

    def _call(self, action, payload=None, timeout=35):
        headers = dict(self.headers)
        if action != 'start':
            if not self._secret:
                raise HumanChallengeError('human_session_not_found', 404)
            headers.update({'X-GSH-Human-Session': self._secret[0], 'X-GSH-Human-Lease': self._secret[1]})
        try:
            doc, _ = self.fetch(self.origin + self.paths[action], method='POST', payload={} if payload is None and action == 'start' else payload,
                                headers=headers, timeout=timeout, max_bytes=MAX_REPLY)
        except urllib.error.HTTPError as exc:
            code, refresh = '', False
            try:
                body = json.loads(exc.read(65536))
                code, refresh = body.get('code'), body.get('refreshRequired') is True
            except (ValueError, OSError, AttributeError):
                pass
            finally:
                exc.close()
            raise HumanChallengeError(code or ('human_session_busy' if exc.code == 429 else 'human_service_unavailable'), exc.code, refresh) from None
        except (OSError, ValueError, RuntimeError):
            raise HumanChallengeError('human_service_unavailable', 503) from None
        if not isinstance(doc, dict):
            raise HumanChallengeError('human_service_unavailable', 502)
        return doc

    def start(self, published):
        if set(published) != set(CONTEXT_KEYS):
            raise HumanChallengeError('human_context_required', 400)
        doc = self._call('start', dict(published))
        sid, lease = doc.get('sessionId'), doc.get('lease')
        if not (isinstance(sid, str) and re.fullmatch(r'[A-Za-z0-9_-]{32}', sid) and isinstance(lease, str) and re.fullmatch(r'[A-Za-z0-9_-]{43}', lease)):
            raise HumanChallengeError('human_service_unavailable', 502)
        self._secret = (sid, lease)
        return {'state': 'awaiting_first_frame'}

    def frame(self):
        return self._call('frame')

    def input(self, action):
        return self._call('input', action)

    def resume(self):
        doc = self._call('resume')
        if doc.get('browserClosed') is True:
            self._secret = None
        return doc

    def cancel(self):
        if not self._secret:
            return
        try:
            self._call('cancel', timeout=8)
        except HumanChallengeError:
            pass
        finally:
            self._secret = None

    @property
    def active(self):
        return self._secret is not None


def client_for(provider, variant, fetch_capabilities, fetch):
    """A client for the first resolver endpoint of this source that announces the contract, or None."""
    from .gamesourcehub_resolver import _capabilities_endpoint
    from .manager_shared import GSH_CLIENT_HEADERS
    for endpoint in provider._gsh_resolver_endpoints(variant, {}):
        try:
            caps = fetch_capabilities(_capabilities_endpoint(endpoint))
        except Exception:
            continue
        paths = advertised(caps)
        if paths:
            parts = urllib.parse.urlsplit(endpoint)
            if parts.scheme == 'https' and parts.hostname:
                return HumanChallengeClient(f'https://{parts.netloc}', paths, fetch, GSH_CLIENT_HEADERS)
    return None


def parts_from(doc, variant, name=''):
    """Download parts of one resolved link, or [] when GameSourceHub did not certify its targets ready."""
    if doc.get('schema') != 'gamesourcehub-human-continuation-v1' or doc.get('uriTargetsReady') is not True:
        return []
    from .gamesourcehub_resolver import _target_part
    from .gsh_resolution_guard import target_ready
    targets = [row for row in doc.get('targets') or [] if isinstance(row, dict)][:8]
    if not targets or not all(target_ready(row) for row in targets):
        return []
    parts = [part for row in targets if (part := _target_part(row, doc, variant))]
    if len(parts) != len(targets):
        return []
    if len(parts) == 1 and name:
        parts[0]['filename'] = name
    return parts
