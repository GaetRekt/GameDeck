"""Retire one owner's obsolete snapshot; active readers remain untouched."""

from .catalog_parse_probe import record_parse_origin
from .catalog_runtime_delta import remember_light_snapshot

def current_snapshot(owner, key):
    candidate=getattr(owner,'_rc',None)
    return candidate if candidate and candidate['key']==key and key is not None else None

def refuse_while_stopping(owner):
    """Seconds of parsing for nobody: the plugin is being stopped (`catalog_apart`)."""
    host=getattr(owner,'_apart',None)
    if host is not None and host.stopping():raise RuntimeError('The plugin stops: the catalogue is not read')

def retire_for_parse(owner, seeded):
    record_parse_origin(owner,seeded)
    remember_light_snapshot(owner,getattr(owner,'_rc',None))
    previous=getattr(owner,'_rc',None)
    owner._last_parse_replacement={
        'retired_owned_rows':len(previous.get('rows') or []) if isinstance(previous,dict) else 0,
        'had_light':bool(isinstance(previous,dict) and previous.get('light') is not None),
        'seeded':bool(seeded),
    }
    # This local must not become another owner while drop_read_cache releases its
    # own reference. External readers keep their independent immutable snapshot.
    previous=None
    owner.drop_read_cache()
