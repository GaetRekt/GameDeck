"""The one door every public RPC goes through.

Whatever arrives over Decky's socket — from GameDeck's own interface, from another plugin, from a page of an older
version — reaches an RPC with the types its signature declares:

* an argument of the wrong type is treated as absent: it takes the parameter's default, or the plain value of the
  declared type. An absent argument is the path every RPC already answers in a structured way; before this, 80 RPCs
  raised ``TypeError`` / ``ValueError`` / ``OverflowError`` on a number where a text was expected and the like;
* a missing argument takes the same plain value, an argument in excess is dropped;
* « nothing » stays nothing where the signature declares it: a parameter whose default is ``None`` receives the
  ``None`` it is given. A cancelled mode choice is ``mode = None``; made a text, it was an unknown mode;
* text is passed as it is — a path may legitimately carry bytes that are not UTF-8, and must come back unchanged.
  Decky's own socket cannot carry such a text: the interface sends each of those bytes as U+FDD0 and two hexadecimal
  digits (`src/core/socketText.ts`), and the door turns them back before anything else (`restored`).

It also counts calls and time per RPC, for the diagnostic report: what the interface really asks, how often, and
what it waits for — and keeps the moment each RPC was last asked, for work that should wait until nobody is looking
(`since_asked`).
"""
import functools
import inspect
import math
import re
import time

_PLAIN = {'str': '', 'int': 0, 'bool': False, 'dict': dict, 'list': list}
_STATS = {}
_COERCED = {}
_ASKED = {}
_RUNNING = {}
MAX_INT_TEXT = 40
_MARK = '\ufdd0'
_CARRIED = re.compile('\ufdd0(00|[89A-F][0-9A-F])')
_DEEPEST = 8


def restored(value, depth=0):
    """An argument as it was before the interface made it fit for Decky's socket: U+FDD0 and a byte in two
    hexadecimal digits is that byte as Python hands it in a file name (a lone surrogate), U+FDD0 `00` is U+FDD0
    itself. Texts inside lists and objects too, keys included. The very same object when nothing was carried."""
    if isinstance(value, str):
        if _MARK not in value: return value
        return _CARRIED.sub(lambda m: _MARK if m.group(1) == '00' else chr(0xDC00 + int(m.group(1), 16)), value)
    if depth >= _DEEPEST: return value
    if isinstance(value, list):
        out = None
        for index, item in enumerate(value):
            new = restored(item, depth + 1)
            if new is not item:
                if out is None: out = list(value)
                out[index] = new
        return value if out is None else out
    if isinstance(value, dict):
        out = None
        for key, item in value.items():
            name, new = restored(key, depth + 1), restored(item, depth + 1)
            if name is key and new is item: continue
            if out is None: out = dict(value)
            if name is not key: del out[key]
            out[name] = new
        return value if out is None else out
    return value


def _kind(annotation):
    name = getattr(annotation, '__name__', None) or str(annotation)
    return name if name in _PLAIN else ''


def _plain(kind):
    value = _PLAIN[kind]
    return value() if callable(value) else value


def coerce(value, kind):
    """``(value of the declared kind, whether the given one was unusable)``."""
    if kind == 'str':
        if isinstance(value, str): return value, False
        if isinstance(value, bool) or value is None: return '', value is not None
        if isinstance(value, int): return str(value), False
        if isinstance(value, float) and math.isfinite(value): return (str(int(value)) if value == int(value) else str(value)), False
        return '', True
    if kind == 'int':
        if isinstance(value, bool): return int(value), False
        if isinstance(value, int): return value, False
        if isinstance(value, float): return (int(value), False) if math.isfinite(value) else (0, True)
        if value is None: return 0, False
        if isinstance(value, str) and len(value) <= MAX_INT_TEXT:
            text = value.strip()
            try: return (int(text), False) if text else (0, False)
            except ValueError:
                try:
                    number = float(text)
                    return (int(number), False) if math.isfinite(number) else (0, True)
                except (ValueError, OverflowError): return 0, True
        return 0, True
    if kind == 'bool':
        if isinstance(value, (bool, int, float, str)) or value is None: return bool(value), False
        return bool(value), False  # a container: empty is false, as the code already read it
    if kind == 'dict':
        if isinstance(value, dict): return value, False
        return {}, value is not None
    if kind == 'list':
        if isinstance(value, list): return value, False
        return [], value is not None
    return value, False


def _plan(fn):
    rows = []
    for param in list(inspect.signature(fn).parameters.values())[1:]:
        if param.kind not in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY): return None
        rows.append((param.name, _kind(param.annotation), param.default is not param.empty, param.default))
    return tuple(rows)


def _note(name, param, value):
    key = f'{name}.{param}:{type(value).__name__}'
    if key in _COERCED or len(_COERCED) < 200: _COERCED[key] = _COERCED.get(key, 0) + 1


def _wrap(name, fn):
    plan = _plan(fn)
    if plan is None: return fn
    names = {row[0] for row in plan}

    @functools.wraps(fn)
    async def rpc(self, *args, **kwargs):
        call = []
        for index, (param, kind, has_default, default) in enumerate(plan):
            if index < len(args): given, present = args[index], True
            elif param in kwargs: given, present = kwargs[param], True
            else: given, present = None, False
            if not present:
                call.append(default if has_default else (_plain(kind) if kind else None)); continue
            given = restored(given)
            if given is None and has_default and default is None:
                # « Nothing » is an answer the signature itself declares: a cancelled mode choice is `mode = None`.
                # Made a text, it was an unknown mode — « Annuler » and B did nothing but an error.
                call.append(None); continue
            if not kind:
                call.append(given); continue
            value, unusable = coerce(given, kind)
            if unusable:
                _note(name, param, given)
                value = default if has_default and isinstance(default, type(value)) else value
            call.append(value)
        if len(args) > len(plan) or any(key not in names for key in kwargs): _note(name, '*', len(args))
        row = _STATS.get(name)
        if row is None: row = _STATS[name] = [0, 0, 0.0, 0.0, 0.0]
        started = time.perf_counter()
        _RUNNING[name] = _RUNNING.get(name, 0) + 1
        try:
            return await fn(self, *call)
        except BaseException:
            row[1] += 1
            raise
        finally:
            _RUNNING[name] -= 1
            _ASKED[name] = time.monotonic()
            elapsed = (time.perf_counter() - started) * 1000.0
            row[0] += 1; row[2] += elapsed; row[4] = elapsed
            if elapsed > row[3]: row[3] = elapsed
    return rpc


def guard(cls):
    """Wraps every public coroutine RPC defined on ``cls`` or its bases, once."""
    for owner in cls.__mro__:
        for name, fn in list(vars(owner).items()):
            if name.startswith('_') or not inspect.iscoroutinefunction(fn) or getattr(fn, '_gd_rpc_guard', False): continue
            wrapped = _wrap(name, fn)
            if wrapped is not fn:
                wrapped._gd_rpc_guard = True
                setattr(owner, name, wrapped)
    return cls


def since_asked(names):
    """Seconds since one of these RPCs last answered — 0 while one is being answered; ``None`` when none was asked
    since the plugin started."""
    if any(_RUNNING.get(name, 0) > 0 for name in names): return 0.0
    last = max((_ASKED.get(name, 0.0) for name in names), default=0.0)
    return max(0.0, time.monotonic() - last) if last else None


def rpc_stats(limit=40):
    """Counts only: names of RPCs and of their parameters, never an argument."""
    now = time.monotonic()
    rows = [{'rpc': name, 'calls': r[0], 'errors': r[1], 'total_ms': round(r[2], 1), 'max_ms': round(r[3], 1), 'last_ms': round(r[4], 1),
             'ago_s': round(now - _ASKED[name], 1) if name in _ASKED else None} for name, r in list(_STATS.items())]
    rows.sort(key=lambda row: -row['total_ms'])
    return {'rpc_seen': len(rows), 'calls': sum(row['calls'] for row in rows), 'errors': sum(row['errors'] for row in rows),
            'by_time': rows[:limit], 'by_calls': sorted(rows, key=lambda row: -row['calls'])[:12],
            'unusable_arguments': dict(sorted(_COERCED.items(), key=lambda item: -item[1])[:40])}
