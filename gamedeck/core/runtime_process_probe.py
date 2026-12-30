"""Read-only numeric heap/CPU counters and the loader's actual socket code identity."""
import gc
import hashlib
import os
import sys
from pathlib import Path


def process_probe():
    result = {}
    try:
        result['gc'] = {'enabled': gc.isenabled(), 'counts': list(gc.get_count()),
                        'frozen': gc.get_freeze_count(), 'generations': gc.get_stats()}
    except (AttributeError, RuntimeError):
        pass
    try:
        stat = Path('/proc/self/stat').read_text().rpartition(')')[2].split()
        ticks = os.sysconf('SC_CLK_TCK')
        result['cpu'] = {'user_seconds': int(stat[11]) / ticks, 'system_seconds': int(stat[12]) / ticks,
                         'start_ticks': int(stat[19]), 'monotonic_seconds': __import__('time').monotonic()}
    except (OSError, ValueError, IndexError):
        pass
    try:
        values = dict(line.split(':', 1) for line in Path('/proc/self/smaps_rollup').read_text().splitlines() if ':' in line)
        result['memory_kib'] = {key: int(values[key].strip().split()[0]) for key in ('Rss', 'Pss', 'Anonymous', 'Private_Dirty')}
    except (OSError, ValueError, KeyError):
        pass
    return result


def loader_socket_identity():
    """Inspect existing code only; never import/patch the loader or capture locals."""
    rows = []
    for name, module in list(sys.modules.items()):
        if not name.endswith('.localsocket'):
            continue
        cls = getattr(module, 'UnixSocket', None)
        fn = getattr(cls, '_read_single_line', None)
        code = getattr(fn, '__code__', None)
        if code is None:
            continue
        try:
            import dis
            instructions = list(dis.get_instructions(code))[:200]
            # Constant strings are static source, not socket content; retain only
            # empty EOF/line sentinels. No runtime objects, URLs or exception locals.
            ops = [{'offset': i.offset, 'op': i.opname,
                    'arg': (repr(i.argval) if i.opname == 'LOAD_CONST' and i.argval in ('', b'', '\n', b'\n', None) else
                            str(i.argval)[:80] if i.opname in ('LOAD_ATTR', 'LOAD_METHOD', 'LOAD_GLOBAL', 'LOAD_FAST', 'STORE_FAST') else
                            i.arg if i.arg is not None else None)} for i in instructions]
            rows.append({'module': name, 'function': fn.__qualname__,
                         'sha256_bytecode': hashlib.sha256(code.co_code).hexdigest(), 'instructions': ops})
        except (ImportError, TypeError, ValueError):
            continue
    return rows[:2]


def provider_cache_probe(app):
    """Read aggregate sizes only: do not hydrate, copy rows or serialize identifiers."""
    registry = getattr(getattr(app, 'providers', None), 'providers', {})
    fields = {'items':'_items', 'normalized_rows':'_normalized_rows',
              'row_cache':'_row_cache', 'index_rows':'_index_rows_by_id',
              'full_rows':'_index_full_cache'}
    result = {'available':True, 'providers':0, 'snapshots':0, **{key:0 for key in fields}}
    try:
        values = tuple(registry.values()) if isinstance(registry, dict) else ()
        for provider in values[:128]:
            result['providers'] += 1
            for key, attribute in fields.items():
                value = getattr(provider, attribute, None)
                if isinstance(value, (dict, list, tuple)): result[key] += len(value)
            if getattr(provider, '_index_full_snapshot', None) is not None: result['snapshots'] += 1
        result['truncated'] = len(values) > 128
    except (AttributeError, RuntimeError, TypeError):
        return {'available':False}
    return result
