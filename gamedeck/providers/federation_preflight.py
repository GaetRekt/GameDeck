"""Small HTTPS prefix preflight; full catalogue parsing still belongs to refresh."""
import codecs
import json
import time
import urllib.error
import urllib.request
from ..core.secure_fetch import _https_urlopen
from ..core.tls_trust import https_context
from .manager_shared import SOURCE_HTTP_HEADERS
from ..core.i18n import tr

MAX_PREFIX = 64 * 1024


def _supported(doc, kind):
    if kind == 'manifest':
        return isinstance(doc, dict) and ((doc.get('schema') == 1 and isinstance(doc.get('games'), list)) or
            (doc.get('schema') in ('gamesourcehub-manifest-v1', 'gamesourcehub-index-v1') and isinstance(doc.get('items'), list)))
    return isinstance(doc, list) or (isinstance(doc, dict) and any(isinstance(doc.get(k), list) for k in ('downloads', 'games', 'items')))


def validate_candidate(candidate, *, timeout=8):
    """Reject HTML/binary/invalid small docs without acquiring a whole large feed.

    Large JSON prefixes are explicitly provisional: schema/order/completeness are
    validated by the normal streamed refresh, never certified by this preflight.
    No response URL, headers or document content is persisted or returned.
    """
    started = time.monotonic(); data = bytearray(); partial = False
    try:
        request = urllib.request.Request(candidate['url'], headers={**SOURCE_HTTP_HEADERS,
            'Range': f'bytes=0-{MAX_PREFIX-1}', 'Accept-Encoding': 'identity'})
        with _https_urlopen(request, timeout=max(.1, min(8., timeout)), context=https_context()) as response:
            read = getattr(response, 'read1', response.read)
            while len(data) < MAX_PREFIX:
                if time.monotonic()-started >= timeout:raise TimeoutError()
                chunk = read(min(8192, MAX_PREFIX-len(data)))
                if not chunk:break
                data.extend(chunk)
            length = response.headers.get('Content-Length', '')
            content_range = response.headers.get('Content-Range', '')
            partial = len(data) == MAX_PREFIX or (length.isdigit() and int(length) > len(data))
            if content_range and '/' in content_range:
                total = content_range.rsplit('/', 1)[1]
                partial = partial or not total.isdigit() or int(total) > len(data)
        text = codecs.getincrementaldecoder('utf-8-sig')().decode(bytes(data), final=not partial).lstrip()
        if text.startswith('<'):
            return {'ok': False, 'error': tr('Cette adresse renvoie une page HTML ; utiliser une URL de catalogue JSON.', 'This address returns an HTML page; use a JSON catalogue URL.')}
        if not text.startswith(('{', '[')) or (candidate['type'] == 'manifest' and not text.startswith('{')):
            return {'ok': False, 'error': tr('Cette adresse ne renvoie pas un catalogue JSON compatible.', 'This address does not return a compatible JSON catalogue.')}
        if not partial and not _supported(json.loads(text), candidate['type']):
            return {'ok': False, 'error': tr('Le JSON reçu ne contient pas de catalogue compatible.', 'The JSON received holds no compatible catalogue.')}
        return {'ok': True, 'bytes': len(data), 'full_validation': not partial}
    except urllib.error.HTTPError as exc:
        code = exc.code; exc.close()
        return {'ok': False, 'error': f'Catalogue secondaire inaccessible (HTTP {code}).'}
    except (ValueError, UnicodeError):
        return {'ok': False, 'error': tr('Le catalogue secondaire renvoie un JSON invalide.', 'The secondary catalogue returns invalid JSON.')}
    except Exception:
        return {'ok': False, 'error': tr('Vérification du catalogue secondaire indisponible ou délai dépassé.', 'Secondary catalogue check unavailable or time limit reached.')}
