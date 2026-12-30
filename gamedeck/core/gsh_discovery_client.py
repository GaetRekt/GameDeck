"""Negotiate PC domain before public Store reads; legacy service behavior stays explicit."""
from .gsh_discovery import query_discovery, resolve_discovery_entry, _VALID_KINDS
from . import gsh_discovery_kept as kept


def query_pc_discovery(app,kind='capabilities',options=None):
    kind=str(kind or '').lower()
    if kind not in _VALID_KINDS:return query_discovery(app,kind,options)
    if kind!='capabilities':
        caps=kept.query(query_discovery,app,'capabilities')
        if not caps.get('ok') and caps.get('failure_reason') !='missing':return caps
    return kept.query(query_discovery,app,kind,options)
