"""Disk-backed snapshot of a GameSourceHub full manifest.

In compact-index mode the full ``catalog.json`` is only needed to resolve the release the
user is about to install.  Keeping, for every release, its scoring fields plus its whole JSON
text in memory would take ≈1.5× the manifest (~700 MiB for a 450 MiB manifest), with
id → index dictionaries on top.  The spool keeps each release's JSON on disk and only
compact sorted arrays in memory:

* ``offsets``/``lengths`` — one entry per release (12 bytes);
* per identity kind (release/URI/canonical/source/title) a
  sorted ``array('Q')`` of ``hash40(value) << 24 | index``.

A lookup bisects the arrays, reads the few candidate releases with ``os.pread`` and the
caller scores them exactly as before (hash collisions only add candidates; they are
rejected by the scorer).  Memory for 130 000 releases: ~8 MiB instead of ~700 MiB.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unicodedata
from array import array
from bisect import bisect_left, bisect_right
from pathlib import Path
from ..core.i18n import tr

KINDS = ('release_id', 'uri_id', 'canonical_game_id', 'source_id', 'title')
SPOOL_PREFIX = '.gamedeck-gsh-spool-'  # stale ones are removed by secure_fetch_dirs at startup
_IDX_BITS = 24
_IDX_MASK = (1 << _IDX_BITS) - 1
_HASH_MASK = (1 << 40) - 1
MAX_RELEASES = _IDX_MASK


def _norm(kind,value):
    raw=str(value or '').strip()
    return ' '.join(unicodedata.normalize('NFKC',raw).casefold().split()) if kind=='title' else raw

def _key(value):
    return (hash(value) & _HASH_MASK) << _IDX_BITS


class ManifestSpool:
    def __init__(self, directory=None):
        fd, name = tempfile.mkstemp(prefix=SPOOL_PREFIX, suffix='.json', dir=directory)
        self.path = Path(name)
        self._writer = os.fdopen(fd, 'wb')
        self._fd = -1
        self._pos = 0
        self.offsets = array('Q')
        self.lengths = array('I')
        self._keys = {kind: array('Q') for kind in KINDS}
        self.meta = {}
        self.lock = threading.RLock()
        self.closed = False

    def __len__(self):
        return len(self.offsets)

    # -------------------------------------------------------------- building
    def add(self, item, text=None):
        """Append one release (``text`` = its JSON text, re-encoded when omitted)."""
        if not isinstance(item, dict):
            return
        idx = len(self.offsets)
        if idx >= MAX_RELEASES:
            raise ValueError(tr('Catalogue en ligne : trop de versions pour la liste gardée sur le disque', 'Online catalog: too many versions for the list kept on disk'))
        data = (text if isinstance(text, str) else json.dumps(item, ensure_ascii=False, separators=(',', ':'))).encode('utf-8','backslashreplace')
        self._writer.write(data)
        self.offsets.append(self._pos)
        self.lengths.append(len(data))
        self._pos += len(data)
        for kind in ('release_id', 'source_id', 'canonical_game_id'):
            value = str(item.get(kind) or '').strip()
            if value:
                self._keys[kind].append(_key(value) | idx)
        titles={_norm('title',item.get(k)) for k in ('canonical_title','display_title','title')}
        for value in titles-{''}:self._keys['title'].append(_key(value) | idx)
        uri_ids = item.get('uri_ids')
        for value in uri_ids if isinstance(uri_ids, list) else ():
            value = str(value).strip()
            if value:
                self._keys['uri_id'].append(_key(value) | idx)

    def finish(self, meta=None):
        self._writer.flush()
        self._writer.close()
        for kind, values in self._keys.items():
            ordered = array('Q', sorted(values))
            self._keys[kind] = ordered
            time.sleep(0)
        self._fd = os.open(str(self.path), os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0))
        self.meta = dict(meta or {})
        return self

    # --------------------------------------------------------------- reading
    def candidates(self, kind, value):
        value = _norm(kind,value)
        keys = self._keys.get(kind)
        if not value or keys is None or not len(keys):
            return []
        low = _key(value)
        lo, hi = bisect_left(keys, low), bisect_right(keys, low | _IDX_MASK)
        return sorted({keys[i] & _IDX_MASK for i in range(lo, hi)})

    def text(self, idx):
        return os.pread(self._fd, self.lengths[idx], self.offsets[idx]).decode('utf-8')

    def item(self, idx):
        return json.loads(self.text(idx))

    def iter_items(self, start=0):
        """Every release in order (full-scan fallback), reading the spool sequentially."""
        with open(self.path, 'rb') as fh:
            for idx in range(start, len(self.offsets)):
                fh.seek(self.offsets[idx])
                yield idx, json.loads(fh.read(self.lengths[idx]))
                if not idx & 63:
                    time.sleep(0)

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            if not self._writer.closed:
                self._writer.close()
        except OSError:
            pass
        if self._fd >= 0:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = -1
        try:
            self.path.unlink()
        except OSError:
            pass


__all__ = ['KINDS', 'ManifestSpool', 'SPOOL_PREFIX']
