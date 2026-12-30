"""The two answers of GameSourceHub's release index (HTTP 503), contract of GameSourceHub 0.1.427.

``index_preparing``: the index is being built, or the store snapshot replaced — ``retryable: true`` and ``retry_after``
estimated from the progress (5 to 600 s). ``index_unavailable``: ``reason: index_size_limit`` is durable for this
catalogue (``retryable: false``: wait for its next generation, never loop); ``index_preparation_failed`` may be asked
again after ``retry_after``. Before 0.1.427 every 503 was « index_preparing, retry_after 2 », even when the build failed
each time: GameDeck said « prépare son index » for an index that never came.
"""
import json
from ..core.i18n import tr

CODES = {'index_preparing', 'index_unavailable'}


def index_status(exc):
    """(code, retryable, retry_after seconds, reason) from a 503 body, or None when it is not one of the two answers."""
    try:
        doc = json.loads(exc.read(8192))
    except (ValueError, AttributeError, OSError, TypeError):
        return None
    if not isinstance(doc, dict) or doc.get('code') not in CODES:
        return None
    try:
        wait = max(0, min(600, int(float(doc.get('retry_after') or 0))))
    except (TypeError, ValueError, OverflowError):
        wait = 0
    return doc['code'], doc.get('retryable') is not False, wait, str(doc.get('reason') or '')


def index_text(code, reason):
    if code == 'index_preparing':
        return tr('Le catalogue en ligne prépare la liste des téléchargements.', 'The online catalog is preparing the download list.')
    if reason == 'index_size_limit':
        return tr(('Liste des téléchargements indisponible pour ce catalogue (trop grande) : '
                'elle reviendra avec sa prochaine mise à jour.'), ('Download list unavailable for this catalog (too large): '
                'it will come back with its next update.'))
    return tr('Liste des téléchargements momentanément indisponible.', 'Download list unavailable for the moment.')


def index_answer(exc, http_code, text, wait, context_code):
    """The message, wait, code and « durable » flag of an HTTP error, read from the index answer when it is one."""
    status = index_status(exc) if http_code == 503 else None
    if not status:
        return text, wait, context_code, False
    code, retryable, retry_after, reason = status
    return index_text(code, reason), (retry_after or wait) if retryable else 0, code, not retryable
