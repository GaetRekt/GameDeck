"""Stable external metadata facade."""
import threading
from pathlib import Path

from .secure_fetch import fetch_json, fetch_json_request  # compatibility transport seams
from .atomic_io import atomic_write_chunks  # compatibility cache-write seam
from .external_metadata_shared import _esc
from .external_metadata_igdb import ExternalIgdbMixin
from .external_metadata_pcgw import ExternalPcgwMixin
from .external_metadata_state import ExternalMetadataStateMixin
from .external_metadata_lookup import ExternalMetadataLookupMixin


class ExternalMetadata(ExternalMetadataLookupMixin, ExternalMetadataStateMixin, ExternalIgdbMixin, ExternalPcgwMixin):
    def __init__(self, cache_dir, settings, scorer, logs=None):
        self.cache_path=Path(cache_dir)/'external-metadata-cache.json';self.token_path=Path(cache_dir)/'igdb-token.json'
        self.settings=settings;self.score=scorer;self.logs=logs;self._lock=threading.RLock();self._cache=None;self._dirty=False
        self._generation=0;self._token=None;self._last={'igdb':0.0,'pcgw':0.0};self._down_until={'igdb':0.0,'pcgw':0.0};self._fail_streak={'igdb':0,'pcgw':0}


__all__=['ExternalMetadata','_esc']
