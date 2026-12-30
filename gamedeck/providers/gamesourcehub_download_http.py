"""Small private GameSourceHub reads: verified TLS, same-origin, no response cache."""
import json; from ..core.i18n import tr
import time
import urllib.error
import urllib.parse
import urllib.request
from ..core.tls_trust import https_context
from ..core.runtime_metrics import count, span
from .manager_shared import GSH_CLIENT_HEADERS
from .gsh_index_status import index_answer
from ..core.gsh_api_diagnostics import Attempt, operation

MAX_BYTES, TIMEOUT = 2 * 1024 * 1024, 8.0


class StoreDownloadError(RuntimeError):
    def __init__(self, message, code='gsh-download-error', retry_after=0, *, retryable=True, refresh_required=False):
        super().__init__(message)
        self.code, self.retry_after = code, retry_after
        self.retryable, self.refresh_required = retryable, refresh_required


def origin(url):
    try:
        p = urllib.parse.urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username is not None or p.password is not None:return None
        return p.hostname.casefold(), p.port or 443
    except ValueError:return None


def release_endpoint(provider_url, release_id):
    if not origin(provider_url) or any(ord(c) <= 32 or ord(c) == 127 for c in provider_url):return ''
    p = urllib.parse.urlsplit(provider_url)
    if '/raw/' in p.path or p.hostname in {'github.com', 'raw.githubusercontent.com'}:return ''
    pos = p.path.find('/download/exports/unified/')
    if pos < 0:pos = p.path.find('/unified/')
    if pos < 0 and not p.path.endswith(('/catalog.json', '/catalog.index.json')):return ''
    prefix = p.path[:pos] if pos >= 0 else ''
    return urllib.parse.urlunsplit(('https', p.netloc, prefix + '/api/store-downloads/releases/' + urllib.parse.quote(release_id, safe=''), '', ''))


class SameOriginRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, url):self.initial = origin(url)
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if origin(newurl) != self.initial or not origin(newurl):
            raise StoreDownloadError(tr('Le catalogue en ligne a renvoyé vers une autre adresse : refusé.', 'The online catalog sent to another address: refused.'))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def retry_seconds(value):
    from .gsh_resolution_guard import retry_seconds as observed_delay
    return observed_delay(value)


@operation
def fetch_release(url, *, operation='downloads.unit'):
    """None only proves the optional route is absent; never fallback on 401/503."""
    started = time.monotonic()
    attempt = Attempt(url, 'release')
    request = urllib.request.Request(url, headers=attempt.headers({**GSH_CLIENT_HEADERS, 'Accept': 'application/json', 'Accept-Encoding': 'identity', 'Cache-Control': 'no-store'}))
    opener = urllib.request.build_opener(SameOriginRedirect(url), urllib.request.HTTPSHandler(context=https_context()))
    try:
        count(operation+'.http')
        with span(operation+'.fetch'), opener.open(request, timeout=TIMEOUT) as response:
            attempt.response(response.headers, status=getattr(response,'status',200))
            length = response.headers.get('Content-Length')
            if length and int(length) > MAX_BYTES:raise StoreDownloadError(tr('Réponse du catalogue en ligne trop volumineuse.', 'The online catalog’s answer is too large.'))
            data = bytearray()
            while True:
                if time.monotonic() - started >= TIMEOUT:raise TimeoutError()
                part = response.read1(min(65536, MAX_BYTES + 1 - len(data)))
                if not part:break
                data.extend(part)
                if len(data) > MAX_BYTES:raise StoreDownloadError(tr('Réponse du catalogue en ligne trop volumineuse.', 'The online catalog’s answer is too large.'))
            count(operation+'.bytes', len(data))
            return json.loads(data.decode('utf-8-sig'))
    except urllib.error.HTTPError as exc:
        attempt.error(exc)
        try:
            code = exc.code
            if code == 404:
                # FastAPI's missing-route reply differs from an authoritative missing release.
                try:absent = json.loads(exc.read(8192)).get('detail') == 'Not Found'
                except (ValueError, AttributeError, OSError):absent = False
                if absent:return None
            wait = retry_seconds(exc.headers.get('Retry-After')) if code in {429, 503} else 0
            # 404 for the list of a game's releases: the service does not offer that game to this client (see the test).
            unoffered = code == 404 and operation == 'downloads.release_list'
            text = (tr('Le catalogue en ligne refuse les téléchargements à cette console ; vérifier son réglage.', 'The online catalog refuses downloads to this console; check its setting.')
                    if code in {401, 403} else tr('Le catalogue en ligne ne propose pas ce jeu au Catalogue.', 'The online catalog does not offer this game to the Catalog.') if unoffered
                    else tr('Version absente ou ambiguë dans le catalogue publié.', 'Version missing or ambiguous in the published catalogue.') if code == 404
                    else tr('Version inutilisable dans le catalogue en ligne.', 'Version not usable in the online catalog.') if code == 409
                    else tr('Le catalogue en ligne prépare sa liste ou est occupé.', 'The online catalog is preparing its list or is busy.') if code in {429, 503}
                    else tr('Téléchargements du catalogue en ligne indisponibles.', 'The online catalog’s downloads are unavailable.'))
            context_code = 'gsh-game-not-offered' if unoffered else 'gsh-download-http'
            if code == 409:
                try:
                    detail = json.loads(exc.read(8192))
                    reason = detail.get('code') or detail.get('error')
                    if isinstance(detail.get('detail'), dict):reason = detail['detail'].get('code') or detail['detail'].get('error')
                    if isinstance(reason, str) and reason in {'release_game_mismatch','catalog_revision_mismatch','release_source_mismatch','source_identity_conflict','release_client_domain_mismatch','execution_context_mismatch'}:context_code = reason
                except (ValueError, AttributeError, OSError):pass
                text = {
                    'catalog_revision_mismatch': tr('Catalogue actualisé ; actualiser les versions avant de sélectionner cette version.', 'Catalogue refreshed; refresh the versions before selecting this version.'),
                    'execution_context_mismatch': tr('Contexte de plateforme modifié ; actualiser les versions avant de sélectionner cette version.', 'Platform context changed; refresh the versions before selecting this version.'),
                    'release_source_mismatch': tr('Provenance de sélection modifiée ; actualiser les versions avant de sélectionner cette version.', 'Selection origin changed; refresh the versions before selecting this version.'),
                }.get(context_code, text)
            text, wait, context_code, durable = index_answer(exc, code, text, wait, context_code)  # Index codes
            trace = attempt.row.get('traceId');suffix = tr(f' Trace : {trace}.', f' Trace: {trace}.') if trace else ''
            error = StoreDownloadError(f'{text} (HTTP {code})' + (tr(f' Réessayer dans {wait} s.', f' Try again in {wait} s.') if wait else '') + suffix, context_code, wait, retryable=code not in {401,403,409} and not unoffered and not durable, refresh_required=code == 409)
            attempt.row.setdefault('errorCode',context_code)
            attempt.row.update(refreshRequired=error.refresh_required, retryable=error.retryable)
            raise error from None
        finally:exc.close()
    except StoreDownloadError:raise
    except Exception as exc:
        attempt.error(exc)
        attempt.row['failureType']='local_or_network'
        raise StoreDownloadError(tr('Le catalogue en ligne a mal répondu ou trop tard.', 'The online catalog answered wrongly or too late.')) from None
    finally:attempt.finish()
