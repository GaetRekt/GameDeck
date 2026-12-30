"""Stable plan identity; presentation and list positions never select files."""
import hashlib
import json
import re
from .gamesourcehub_download_http import StoreDownloadError
from ..core.i18n import tr


def runtime_plan_token(base_id, option_id, parts):
    groups = sorted((str(p.get('gsh_group_id') or ''), str((p.get('uris') or [{}])[0].get('uri_id') or (p.get('uris') or [{}])[0].get('url') or ''), sorted(
        str(u.get('uri_id') or u.get('url') or '') for u in p.get('uris') or [])) for p in parts)
    return hashlib.sha256(json.dumps([base_id, option_id, groups], separators=(',', ':')).encode()).hexdigest()[:16]


def bind_release_selection(methods, document):
    identity = document.get('selectionIdentity')
    if identity is None:return methods  # Old services keep their existing contract.
    revision = identity.get('releaseRevision') if isinstance(identity, dict) else None
    if (not isinstance(revision, str) or not re.fullmatch('[0-9a-f]{64}', revision)
            or identity.get('schema') != 'gamesourcehub-selection-identity-v1'
            or any(identity.get(key) != document.get(key) for key in ('release_id', 'canonical_game_id'))):
        raise StoreDownloadError(tr('Ce choix ne correspond plus à la version ; actualiser la version.', 'This choice no longer matches the version; refresh the version.'), 'gsh-download-identity')
    for method in methods:
        suffix = hashlib.sha256((document['release_id'] + ':' + revision).encode()).hexdigest()[:16]
        method['variant_id'] = str(method.get('variant_id') or '') + '-rev-' + suffix
        method['id'] = str(method.get('base_id') or '') + '::method:' + method['variant_id']
        method['gsh_release_revision'] = revision
    return methods


def known_part_size(part):
    values = [u.get('size_bytes') for u in part.get('mirrors') or []]
    declared = part.get('size_bytes')
    if isinstance(declared, int) and not isinstance(declared, bool) and declared > 0:values.append(declared)
    known = {x for x in values if isinstance(x, int) and not isinstance(x, bool) and x > 0}
    primary = declared if isinstance(declared, int) and not isinstance(declared, bool) and declared > 0 else (values[0] if values else None)
    return primary if len(known) == 1 and isinstance(primary, int) and not isinstance(primary, bool) and primary > 0 else None
