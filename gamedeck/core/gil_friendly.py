"""GIL-friendly handling of very large JSON documents.

Decky runs every plugin RPC on one asyncio thread.  GameDeck already moves heavy
catalogue work to worker threads, but three C-level operations still hold the GIL for
their whole duration, whatever thread runs them, and therefore froze Decky (and every
other Decky plugin) while they ran:

* ``json.loads`` of ``catalog.json`` / a provider manifest (30-100+ MiB): measured
  ~1 s per 64 MiB parse on a 40k-release catalogue;
* the deallocation cascade when the last reference to such a tree is dropped;
* the cyclic-GC pass over every container allocated while collection was deferred
  (handled in ``catalog_perf.defer_cyclic_gc``).

``cooperative_json_loads`` parses large documents element by element, yielding the GIL
between small slices, and interns object keys across elements exactly like the C
scanner does within one call (same memory footprint as ``json.loads``).  Any input it
does not fully understand is handed to ``json.loads`` unchanged, so accepted values and
raised errors are identical to the standard parser.
"""
from __future__ import annotations

import json
import time
from json.decoder import WHITESPACE, scanstring

from .catalog_perf import defer_cyclic_gc

COOPERATIVE_MIN_CHARS = 4 * 1024 * 1024
_SLICE = 64
_ws = WHITESPACE.match


class _Fallback(Exception):
    """Anything unusual: let the standard parser decide (value or exact error)."""


def _decoder(memo):
    intern = memo.setdefault
    return json.JSONDecoder(object_pairs_hook=lambda pairs: {intern(k, k): v for k, v in pairs})


def _array(s, i, dec):
    """Array whose elements are decoded one C-scanner call at a time."""
    i = _ws(s, i + 1).end()
    out = []
    if s[i] == ']':
        return out, i + 1
    count = 0
    while True:
        value, i = dec.raw_decode(s, i)
        out.append(value)
        count += 1
        if not count % _SLICE:
            time.sleep(0)
        i = _ws(s, i).end()
        ch = s[i]
        if ch == ']':
            return out, i + 1
        if ch != ',':
            raise _Fallback
        i = _ws(s, i + 1).end()


def _object(s, i, dec, memo, top):
    """Object walked key by key; only the document's own members recurse once more."""
    i = _ws(s, i + 1).end()
    out = {}
    if s[i] == '}':
        return out, i + 1
    intern = memo.setdefault
    count = 0
    while True:
        if s[i] != '"':
            raise _Fallback
        key, i = scanstring(s, i + 1)
        i = _ws(s, i).end()
        if s[i] != ':':
            raise _Fallback
        i = _ws(s, i + 1).end()
        ch = s[i]
        if top and ch == '[':
            value, i = _array(s, i, dec)
        elif top and ch == '{':
            value, i = _object(s, i, dec, memo, False)
        else:
            value, i = dec.raw_decode(s, i)
        out[intern(key, key)] = value
        count += 1
        if not count % _SLICE:
            time.sleep(0)
        i = _ws(s, i).end()
        ch = s[i]
        if ch == '}':
            return out, i + 1
        if ch != ',':
            raise _Fallback
        i = _ws(s, i + 1).end()


def cooperative_json_loads(text, *, min_chars=None):
    """``json.loads`` that never holds the GIL for more than one small element."""
    limit = COOPERATIVE_MIN_CHARS if min_chars is None else int(min_chars)
    if not isinstance(text, str) or len(text) < limit:
        return json.loads(text)
    try:
        start = _ws(text, 0).end()
        if start >= len(text) or text[start] not in '{[':
            raise _Fallback
        memo = {}
        dec = _decoder(memo)
        # A cold 64 MiB parse allocates ~1M containers: without deferral the collector
        # runs several full passes over them mid-parse, each one GIL-holding.
        with defer_cyclic_gc():
            if text[start] == '{':
                value, end = _object(text, start, dec, memo, True)
            else:
                value, end = _array(text, start, dec)
        if _ws(text, end).end() != len(text):
            raise _Fallback
        return value
    except (_Fallback, IndexError, ValueError, RecursionError):
        # ValueError covers JSONDecodeError: the standard parser produces the exact
        # historical error (or accepts a construct this fast path does not handle).
        return json.loads(text)


def release_owned(*containers, chunk=256):
    """Empty large containers the caller exclusively owns, in bounded slices.

    Dropping the last reference to a 20k-40k row list/dict frees the whole tree in one
    GIL-holding cascade (~150 ms measured); when that happened on the event-loop thread
    (a coroutine local going out of scope, ``old=None``) every RPC froze.  Call this from
    a worker thread.  Only the top level of each container is emptied: nested values
    are never mutated, so they may safely be shared with live data.
    """
    chunk = max(16, int(chunk or 256))
    for obj in containers:
        if isinstance(obj, dict):
            count = 0
            while obj:
                obj.popitem()
                count += 1
                if not count % chunk:
                    time.sleep(0)
        elif isinstance(obj, list):
            while obj:
                del obj[-chunk:]
                time.sleep(0)


__all__ = ['COOPERATIVE_MIN_CHARS', 'cooperative_json_loads', 'release_owned']
