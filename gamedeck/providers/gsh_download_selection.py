"""Additive 0.1.237 selection verdicts and bounded presentation metadata."""
import re
from .gsh_method_size import size_metadata

def selection_blocked(row):
    if not isinstance(row,dict):return False
    availability=row.get('availability') if isinstance(row.get('availability'),dict) else {}
    issues=row.get('issues') if isinstance(row.get('issues'),list) else []
    conflicts={'conflicting_download_metadata','conflicting_mirror_metadata'}
    return row.get('selection_blocked') is True or any(isinstance(x,str) and x in conflicts for x in (availability.get('reason'),row.get('code'))) or any(isinstance(x,str) and x in conflicts for x in issues)

def release_selection_blocked(item):
    if selection_blocked(item):return True
    block=item.get('download_options') if isinstance(item,dict) else None
    options=block.get('options') if isinstance(block,dict) else None
    if not isinstance(options,list) or not options:return False
    if len(options)>128:return True
    def blocked_option(option):
        if selection_blocked(option):return True
        groups=option.get('groups') if isinstance(option,dict) else None
        return isinstance(groups,list) and (len(groups)>256 or any(isinstance(g,dict) and g.get('required') is not False and selection_blocked(g) for g in groups))
    return all(blocked_option(o) for o in options)

def display_metadata(raw):
    if not isinstance(raw,dict):return {}
    out=size_metadata(raw);label=raw.get('displayLabel')
    if isinstance(label,str) and label.strip():out['displayLabel']=re.sub(r'[\x00-\x1f\x7f]',' ',label).strip()[:256]
    hosting=raw.get('hosting')
    if isinstance(hosting,dict):
        safe={}
        for key in ('entryHost','declaredHoster','destinationHost'):
            value=hosting.get(key)
            if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9.-]{1,253}',value):safe[key]=value
        for key in ('requiresResolution','fileEquivalenceVerified'):
            if isinstance(hosting.get(key),bool):safe[key]=hosting[key]
        if 'destinationHost' in hosting and hosting['destinationHost'] is None:safe['destinationHost']=None
        if safe:out['hosting']=safe
    return out
