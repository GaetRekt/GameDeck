"""Read-only legacy torrent identity bridge for installation verification."""
import re
from .gamesourcehub_download_contract import trusted_hint
from .gamesourcehub_transport import _split_gsh_method_id
from ..core.runtime_metrics import count


def persisted_source_identity(provider, gid, entry):
    base, method = _split_gsh_method_id(gid)
    sources = entry.get('sources') or []
    exact = next((row for row in sources if isinstance(row, dict)
                  and row.get('provider') == provider.id and row.get('id') == base), None)
    if exact is not None:
        return gid, exact
    # Old installations kept the torrent hash as their source ID. Current GSH
    # rows use release IDs but retain that same hash in uri_ids. Never guess by
    # title, version, source name or list order, and never modify persisted IDs.
    legacy = re.fullmatch(r'(gsh-.+)-btih:([0-9a-fA-F]{40})', base)
    if not legacy:
        return gid, None
    prefix, infohash = legacy.groups()
    uri_id = 'btih:' + infohash.lower()
    candidates = []
    for row in sources:
        if not isinstance(row, dict):
            continue
        ident = row.get('id')
        if not isinstance(ident, str) or not ident.startswith(prefix + '-rel:'):
            continue
        if trusted_hint(provider, ident, row) is None:
            continue
        uri_ids = row.get('uri_ids')
        if not isinstance(uri_ids, list):
            continue
        if any(isinstance(value, str) and value.lower() == uri_id for value in uri_ids):
            candidates.append(row)
    if len(candidates) != 1:
        if candidates:
            count('verify.source.alias_ambiguous')
        return gid, None  # Keep the existing full lookup on absent/ambiguous evidence.
    row = candidates[0]
    count('verify.source.alias_match')
    resolved = row['id'] + ('::method:' + method if method else '')
    return resolved, row
