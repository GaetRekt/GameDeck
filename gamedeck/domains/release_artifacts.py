"""A release whose source gives nothing GameDeck can download is no longer offered.

A release can stay in its source's live list while none of its ways gives a file: every direct link needs the source's own
account (account_links), or every way that needs nobody was tried and gave nothing (install_next_method). The list of
releases kept offering it; each choice ended on « No installable artifact », a 404 or « 403 on every mirror ».

Such a release is now noted (``release-artifacts.json``, provider and release id, when and why) and left out of the list of
releases for ``KEEP_S``: its source may publish the file again later, and the next listing after that time offers it again.
"""
import time
from pathlib import Path

from ..core.store import JsonStore

FILE = 'release-artifacts.json'
KEEP_S = 7 * 86400
LIMIT = 500


def _store(holder):
    folder = getattr(holder, 'settings_dir', None)
    return JsonStore(Path(folder) / FILE, {}) if folder else None


def _key(provider, source_id):
    return f'{provider}|{source_id}'


def remember_none(holder, provider, source_id, reason='', now=None):
    """Notes that ``source_id`` of ``provider`` gave nothing to download."""
    store = _store(holder)
    if store is None or not provider or not source_id:
        return False
    at = time.time() if now is None else now

    def put(data):
        data = data if isinstance(data, dict) else {}
        data[_key(provider, source_id)] = {'at': at, 'reason': str(reason or '')[:80]}
        for key in [k for k, v in data.items() if not isinstance(v, dict) or at - float(v.get('at') or 0) > KEEP_S]:
            data.pop(key, None)
        for key in sorted(data, key=lambda k: float(data[k].get('at') or 0))[:max(0, len(data) - LIMIT)]:
            data.pop(key, None)
        return data
    try:
        store.mutate(put)
    except Exception:
        return False
    logs = getattr(holder, 'logs', None)
    if logs is not None:
        try:
            logs.add('info', f'release {source_id}: nothing to download ({reason}); left out of the list for {KEEP_S // 86400} days')
        except Exception:
            pass
    return True


def known_empty(holder, now=None):
    """The releases noted as giving nothing, still within ``KEEP_S``: a set of ``provider|id`` keys."""
    store = _store(holder)
    if store is None:
        return set()
    try:
        data = store.load()
    except Exception:
        return set()
    at = time.time() if now is None else now
    return {k for k, v in (data or {}).items() if isinstance(v, dict) and at - float(v.get('at') or 0) <= KEEP_S}


def offered(holder, rows, now=None):
    """``(rows still offered, how many were left out)``."""
    empty = known_empty(holder, now)
    if not empty:
        return list(rows), 0
    kept = [row for row in rows if _key(str(row.get('provider') or ''), str(row.get('id') or '')) not in empty]
    return kept, len(rows) - len(kept)


__all__ = ['FILE', 'KEEP_S', 'known_empty', 'offered', 'remember_none']
