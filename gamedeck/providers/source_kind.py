"""A source kept as « hydra » whose address serves a GameSourceHub catalogue is read as a manifest.

A console's source list may come from a much older version, written when the address of the
unified catalogue served a Hydra file; the type stayed « hydra ». The file is a GameSourceHub catalogue today. Read as
Hydra, its 51 194 releases carry no download address: the catalogue held them as descriptions only, every card answered
« Aucune version installable », and each search fetched the 564 MB of the file before giving up. The same address
kept as « manifest » on the first console listed a game's versions in under a second.

A GameSourceHub catalogue opens with its schema. Only the first bytes of the address are read; anything else — a
real Hydra file, an address that does not answer, a server that sends the whole file — leaves the source as it is.
"""
import re

from ..core.secure_fetch import fetch_bytes
from .manager_shared import SOURCE_HTTP_HEADERS

HEAD = 4096
_OPENS = re.compile(rb'\A(?:\xef\xbb\xbf)?\s*\{\s*"schema"\s*:\s*"(gamesourcehub-(?:index|manifest)-v1)"')


def announced_schema(url, fetch=fetch_bytes):
    """The GameSourceHub schema the document at ``url`` opens with, '' when it opens with anything else."""
    try:
        data, _meta = fetch(url, headers={**SOURCE_HTTP_HEADERS, 'Range': f'bytes=0-{HEAD - 1}', 'Accept-Encoding': 'identity'},
                            timeout=20, max_bytes=HEAD)
    except Exception:
        return ''
    found = _OPENS.match(data) if isinstance(data, (bytes, bytearray)) else None
    return found.group(1).decode('ascii') if found else ''


def reread_as_manifest(manager, fetch=fetch_bytes):
    """The enabled « hydra » sources whose document is a GameSourceHub catalogue become « manifest », same id, name
    and address. Returns their ids: their rows in the catalogue are still those the Hydra reading left, until the
    source is synchronised again."""
    changed = []
    for row in manager._rows():
        pid, url = str(row.get('id') or ''), str(row.get('url') or '')
        if row.get('type') != 'hydra' or row.get('enabled') is False or not pid or not url.startswith('https://'):
            continue
        if not announced_schema(url, fetch):
            continue
        with manager._load_lock:
            rows = manager._rows()   # read again: the list may have been edited while the address was asked
            hit = next((r for r in rows if r.get('id') == pid and r.get('type') == 'hydra' and r.get('url') == url and r.get('enabled') is not False), None)
            if hit is None:
                continue
            hit['type'] = 'manifest'
            manager._save(rows)
        changed.append(pid)
    return changed
