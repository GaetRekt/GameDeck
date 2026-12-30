"""Bounded cold-parse call sites only: no arguments, paths, URLs or frame retention."""
import sys
from .catalog_idle_probe import cache_lifetime, count_full_read


def record_parse_origin(owner, seeded):
    frames, frame = [], None
    try:
        frame = sys._getframe(1)
        for _ in range(32):
            if frame is None or len(frames) >= 8:break
            module = str(frame.f_globals.get('__name__', ''))
            if module.startswith('gamedeck.') and module != 'gamedeck.core.runtime_metrics':
                frames.append((module.rsplit('.', 1)[-1] + '.' + frame.f_code.co_name)[:100])
            frame = frame.f_back
    except (AttributeError, ValueError):pass
    finally:
        del frame
    if not seeded:count_full_read(owner, frames)
    owner._recent_parse_origins = [*getattr(owner, '_recent_parse_origins', [])[-3:],
                                   {'seeded':bool(seeded), 'frames':frames}]


def parse_origins(owner):
    return [{'seeded':row['seeded'], 'frames':list(row['frames'])}
            for row in getattr(owner, '_recent_parse_origins', [])]


def catalog_state(owner):
    return {'idle_cache':cache_lifetime(owner),'full_parse_resident':getattr(owner, '_rc', None) is not None,
            'index_building':bool(getattr(owner, '_idx_building', None)),
            'full_reads':dict(getattr(owner,'_full_reads',{})),'recent_parses':parse_origins(owner),
            'last_reconcile':{k:(list(v) if isinstance(v,list) else v) for k,v in getattr(owner,'_last_reconcile_probe',{}).items()},
            'last_install_snapshot':dict(getattr(owner,'_last_install_snapshot',{})),
            'last_replacement':dict(getattr(owner,'_last_parse_replacement',{}))}
