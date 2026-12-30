"""The last good answers of the online catalogue, kept on disk and shown at once.

The service may take ten seconds to answer while the interface leaves it five to seven: the Selection, and Découvrir with it, then
had nothing of the Catalogue for as long as that lasted, with not a word in the log. What it answered last is shown at once, whatever
its age in a fortnight, and asked again behind the page, with the time such a service needs. One request at a time for an answer; after a
failure the next one waits a little longer each time.

Kept: what fills a page (`KINDS`), as it was normalised — never a release, a sheet nor a search, whose word must be of today. A
file is named after the address and the token's fingerprint it was read with: another service or another token never meets it.
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from copy import deepcopy
from pathlib import Path

from . import gsh_discovery as discovery
from .atomic_io import atomic_read_text, atomic_write_text
from .i18n import tr

KINDS = {'capabilities', 'home', 'facets', 'collections', 'collection'}
FOLDER = 'online-catalogue'
KEPT_SECONDS = 14 * 86400
MAX_FILES = 32
MAX_BYTES = 4 * 1024 * 1024
# What a request behind the page may take, and how long the next one waits after a failure
PATIENCE = 40
# « Actualiser »: how long the page waits for the new answer before it keeps the last one (its call gives up at 15 s)
REFRESH_WAIT = 11
WAITS = (60, 300, 900)
SAID_EVERY = 1800
# Refusals that more time does not change
SURE = {'access', 'missing', 'disabled', 'unconfigured', 'tls'}

_LOCK = threading.Lock()
_LAST: OrderedDict[tuple, tuple[dict, float, list | None]] = OrderedDict()   # (answer, when, the route it came by)
_RUNNING: dict[tuple, threading.Event] = {}
_FAILED: dict[tuple, tuple[int, float]] = {}
_SAID = {'down': False, 'at': 0.0}


def folder(app):
    base = getattr(app, 'runtime_dir', None)
    return Path(base) / FOLDER if base else None


def _key(app, kind, options):
    """(key, candidates, the token's fingerprint) of an answer that is kept, None for any other."""
    if kind not in KINDS or folder(app) is None:
        return None
    candidates = discovery.discovery_candidates(app)
    if not candidates:
        return None
    asked = options if isinstance(options, dict) else {}
    of = str(asked.get('collection') or '')[:180] if kind == 'collection' else ''
    more = sorted(discovery._params(kind, asked).items()) if kind in ('facets', 'collection') else []
    fingerprint = hashlib.sha256(os.environ.get('GAMEDECK_GSH_DISCOVERY_TOKEN', '').strip().encode('utf-8')).hexdigest()
    return (kind, of, repr(more), repr(candidates), fingerprint), candidates, fingerprint


def _path(app, key):
    return folder(app) / (hashlib.sha256('\n'.join(map(str, key)).encode('utf-8')).hexdigest()[:40] + '.json')


def last(app, key):
    """(answer, when, route) of the last good answer to ``key``, from memory then from the disk, or None."""
    with _LOCK:
        found = _LAST.get(key)
    if found is None:
        try:
            doc = json.loads(atomic_read_text(_path(app, key), max_bytes=MAX_BYTES))
            found = doc['answer'], float(doc['at']), doc.get('route')
        except (OSError, ValueError, KeyError, TypeError):
            return None
        if not isinstance(found[0], dict) or found[0].get('ok') is not True:
            return None
        with _LOCK:
            found = _LAST.setdefault(key, found)
    # (a clock put back by a day at most: still the last one)
    return found if -86400 <= time.time() - found[1] <= KEPT_SECONDS else None


def keep(app, key, answer, route=None):
    """Keep a good answer; a disk that refuses costs nothing but the next cold start."""
    if not isinstance(answer, dict) or answer.get('ok') is not True or answer.get('offline'):
        return
    row = (deepcopy(answer), time.time(), list(route) if route else None)
    with _LOCK:
        _LAST[key] = row
        _LAST.move_to_end(key)
        while len(_LAST) > MAX_FILES:
            _LAST.popitem(last=False)
    try:
        text = json.dumps({'at': row[1], 'answer': row[0], 'route': row[2]}, ensure_ascii=False, separators=(',', ':'))
        if len(text) > MAX_BYTES // 2:
            return
        atomic_write_text(_path(app, key), text)
        files = sorted((p for p in folder(app).glob('*.json') if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in files[MAX_FILES:]:
            old.unlink(missing_ok=True)
    except (OSError, TypeError, ValueError):
        pass


def failing(key):
    """Whether the last request behind the page for ``key`` failed."""
    with _LOCK:
        return key in _FAILED


def running(key):
    """The event of the request under way for ``key``, None without one."""
    with _LOCK:
        return _RUNNING.get(key)


def ask_behind(app, key, ask, again=False):
    """Ask again behind the page: ``ask()`` returns the answer. False when one runs already, or the last failure is too recent (unless the
    player asks: ``again``)."""
    now = time.monotonic()
    with _LOCK:
        times, until = _FAILED.get(key, (0, 0.0))
        if key in _RUNNING or (now < until and not again):
            return False
        done = _RUNNING[key] = threading.Event()

    def work():
        started, answer = time.monotonic(), None
        try:
            answer = ask()
        except Exception:  # said as a failure below
            answer = None
        finally:
            good = isinstance(answer, dict) and answer.get('ok') is True and not answer.get('offline')
            with _LOCK:
                _RUNNING.pop(key, None)
                if good:
                    _FAILED.pop(key, None)
                else:
                    _FAILED[key] = (times + 1, time.monotonic() + WAITS[min(times, len(WAITS) - 1)])
                    while len(_FAILED) > 64:
                        _FAILED.pop(next(iter(_FAILED)))
            done.set()
            said(app, good, time.monotonic() - started, answer)

    threading.Thread(target=work, name='online-catalogue', daemon=True).start()
    return True


def said(app, good, seconds, answer=None, nothing=False):
    """One line in the log when the service stops answering in time, one when it answers again; nothing in between for half an hour."""
    now = time.monotonic()
    with _LOCK:
        if good:
            if not _SAID['down']:
                return
            _SAID.update(down=False, at=now)
        else:
            if _SAID['down'] and now - _SAID['at'] < SAID_EVERY:
                return
            _SAID.update(down=True, at=now)
    took = f'{seconds:.1f}'
    try:
        if good:
            app.logs.add('info', tr(f'Catalogue en ligne : répond de nouveau (en {took} s)', f'Online catalog: answering again (in {took} s)'))
        else:
            why = str((answer or {}).get('failure_reason') or 'timeout')[:40]
            app.logs.add('warning', tr(f'Catalogue en ligne : pas de réponse en {took} s ({why})', f'Online catalog: no answer in {took} s ({why})')
                         + (tr(' ; redemandé en arrière-plan', '; asked again in the background') if nothing else tr(' ; la dernière bonne réponse reste affichée', '; the last good answer stays on screen')))
    except Exception:  # the log never costs the page
        pass


def shown(answer, key):
    """A kept answer as the page gets it: `offline` once the request behind it has failed (the page says so)."""
    return {**deepcopy(answer), 'kept': True, **({'offline': True} if failing(key) else {})}


def query(ask, app, kind='capabilities', options=None):
    """``ask`` (gsh_discovery.query_discovery) through what is kept: the last good answer at once, asked again behind the page when it is
    not of the last minutes; a first answer that is too slow for the page is asked again too, with the time it needs."""
    found = _key(app, kind, options)
    if found is None:
        return ask(app, kind, options)
    key, candidates, fingerprint = found
    refresh = isinstance(options, dict) and options.get('refresh') is True
    known = last(app, key)

    def behind():
        if kind != 'capabilities' and not discovery._known_route(candidates, fingerprint):
            caps = ask(app, 'capabilities', None, patience=PATIENCE)
            if not caps.get('ok'):
                return caps
        answer = ask(app, kind, options, patience=PATIENCE)
        keep(app, key, answer, discovery._known_route(candidates, fingerprint))
        return answer

    if known:
        answer, at, route = known
        if kind == 'capabilities':
            discovery.restore_route(candidates, fingerprint, route, answer)
        fresh = 0 <= time.time() - at < discovery._CACHE_TTL[kind] and not failing(key)
        if fresh and not refresh:
            return deepcopy(answer)
        ask_behind(app, key, behind, again=refresh)
        if refresh:
            under_way = running(key)
            if under_way and under_way.wait(REFRESH_WAIT):
                now = last(app, key)
                if now and now[1] > at:
                    return deepcopy(now[0])
        return shown(answer, key)
    # Nothing kept yet: one already under way behind the page is waited for, a second one would only be slower
    under_way = running(key)
    if under_way:
        under_way.wait(9)
        now = last(app, key)
        return deepcopy(now[0]) if now else {'ok': False, 'fallback': True, 'failure_reason': 'timeout', 'error': tr('Le catalogue en ligne répond trop lentement', 'The online catalog answers too slowly')}
    started, answer = time.monotonic(), ask(app, kind, options)
    if answer.get('ok') is True:
        keep(app, key, answer, discovery._known_route(candidates, fingerprint))
        return answer
    if answer.get('failure_reason') and answer['failure_reason'] not in SURE:
        said(app, False, time.monotonic() - started, answer, nothing=True)
        ask_behind(app, key, behind)
    return answer


def forget():
    """The memory of this module as at a start (tests)."""
    with _LOCK:
        _LAST.clear()
        _RUNNING.clear()
        _FAILED.clear()
        _SAID.update(down=False, at=0.0)


__all__ = ['forget', 'query']
