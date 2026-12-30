"""A request for the methods of a version: refused at once when it cannot be one, and bounded as a whole.

a console. A probe asked for the methods of a version with the identifier of a
catalogue card, and a text in place of the version: each call waited 45 s for an answer no source could give, and
could start the loading of a whole catalogue on the way. The first well-formed call that followed, asked with a
forced refresh, answered after 122 s; the next ones in 0.16 s. The forced refresh dropped the cached methods in a
worker thread before the 45 s allowed to the source began: whatever that thread waited for was not counted.

So: a request that cannot name a version is answered at once, with what the call expects; the forced refresh counts
within the 45 s of the request, and when the source answers version by version it is done on the spot, in memory.
"""
import asyncio
import re
import time
from ..core.i18n import tr

BUDGET = 45.0
_CARD = re.compile(r'gd-[0-9a-f]{16}')
EXPECTED = ('get_variants_detailed(provider, id, version, force) attend l’identifiant d’une version et la ligne '
            'complète de cette version, telles que search_catalog ou get_catalog_release_choices les renvoient.')
EXPECTED_EN = ('get_variants_detailed(provider, id, version, force) expects the identifier of a version and the full row '
               'of that version, as search_catalog or get_catalog_release_choices return them.')


def _refused(code, error):
    return {'ok': False, 'items': [], 'code': code, 'error': f'{error} {tr(EXPECTED, EXPECTED_EN)}', 'retryable': False, 'elapsed_ms': 0}


def refusal(gid, source_hint):
    """The answer to a request that cannot name a version, or None."""
    if not isinstance(gid, str) or not gid.strip():
        return _refused('bad-request', tr('Identifiant de version manquant.', 'Version identifier missing.'))
    if source_hint is not None and not isinstance(source_hint, dict):
        return _refused('bad-request', tr('La version doit être donnée par sa ligne complète (un objet), pas par un texte.', 'The version must be given by its full row (an object), not by a text.'))
    if _CARD.fullmatch(gid) and str((source_hint or {}).get('id') or '') != gid:
        return _refused('catalog-id-given', tr(f'« {gid} » est l’identifiant d’une fiche du catalogue, pas celui d’une version.', f'“{gid}” is the identifier of a catalogue page, not of a version.'))
    return None


def remaining(started, budget=BUDGET):
    return max(0.1, budget - (time.monotonic() - started))


async def drop_cached(provider, gid, started, budget=BUDGET):
    """Forced refresh: the cached methods of ``gid`` are dropped within the time allowed to the whole request."""
    state = getattr(provider, '__dict__', {}).get('_gsh_unit_state')
    if isinstance(state, dict) and state.get('used'):
        provider.invalidate_variant_cache(gid)      # the source answers version by version: memory only, no thread to wait for
        return
    await asyncio.wait_for(asyncio.to_thread(provider.invalidate_variant_cache, gid), timeout=remaining(started, budget))


# A source that let the whole time pass was asked again at once, 45 s more each time: seven waits in ten minutes for three
# versions on a console. The interface asks a silent source once more on its own, because the first question may have
# started the loading of a catalogue: that second question is still asked. After it, the answer is given at once for a
# minute. « Réessayer » (force) always asks.
SILENT_FOR = 60.0


def _silences(manager):
    return manager.__dict__.setdefault('_variant_silences', {})


def recently_silent(manager, pid, gid, force=False, clock=time.monotonic):
    count, at = _silences(manager).get((pid, gid), (0, 0.0))
    if force or count < 2 or clock() - at >= SILENT_FOR:
        return None
    return {'ok': False, 'items': [], 'code': 'timeout', 'recent': True, 'retryable': True, 'elapsed_ms': 0,
            'error': tr('La source ne répond pas pour le moment. Réessayer dans une minute, ou choisir une autre version.',
                        'The source is not answering for now. Try again in a minute, or choose another version.')}


def remember_silence(manager, pid, gid, clock=time.monotonic):
    held, now = _silences(manager), clock()
    count, at = held.get((pid, gid), (0, 0.0))
    held[(pid, gid)] = (count + 1 if now - at < 10 * SILENT_FOR else 1, now)
    while len(held) > 256:
        held.pop(next(iter(held)))


def forget_silence(manager, pid, gid):
    _silences(manager).pop((pid, gid), None)


def stage(provider):
    """Where a question to this source stands, for the journal: version by version, or through its whole catalogue."""
    state = getattr(provider, '__dict__', {}).get('_gsh_unit_state')
    if isinstance(state, dict) and state.get('used'):
        return 'version par version'
    return 'catalogue complet chargé' if getattr(provider, '__dict__', {}).get('_row_cache') else 'catalogue complet à lire'
