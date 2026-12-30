"""Stable public Steam Store metadata facade.

The refactor keeps ``SteamStoreMetadata`` and ``StoreRateLimited``
import-compatible while moving the independent AppID-index, transport/cache and
matching/hydration responsibilities into focused mixins.
"""
import threading
import time  # compatibility: historical diagnostics monkeypatch store_metadata.time

from .secure_fetch import fetch_json  # compatibility transport seam

from .store_metadata_shared import StoreRateLimited
from .store_metadata_index import StoreAppIndexMixin
from .store_metadata_transport import StoreTransportMixin
from .store_metadata_match import StoreMatchMixin


class SteamStoreMetadata(StoreAppIndexMixin, StoreTransportMixin, StoreMatchMixin):
    """Optional metadata-only Steam Store association with conservative pacing."""
    MIN_INTERVAL=1.0
    FLOOR_INTERVAL=0.65
    CEIL_INTERVAL=8.0
    MAX_RETRY_AFTER=300
    SEARCH_CACHE_TTL=30*24*3600
    SEARCH_CACHE_EMPTY_TTL=7*24*3600
    SEARCH_CACHE_MAX=60000
    MAX_CACHE=512
    APP_LIST_URL='https://api.steampowered.com/ISteamApps/GetAppList/v2/'
    STORE_APPLIST_URL='https://api.steampowered.com/IStoreService/GetAppList/v1/'
    APP_LIST_TTL=7*24*3600
    APP_LIST_MAX_BYTES=96*1024*1024
    APP_LIST_PERMANENT_RETRY_AFTER=7*24*3600
    APP_LIST_TRANSIENT_RETRY_AFTER=5*60
    web_api_key=None

    def __init__(self,catalog,logs):
        self.catalog=catalog;self.logs=logs
        self._search_cache={};self._details_cache={}
        self._request_lock=threading.Lock();self._last_request=0.0;self._cooldown_until=0.0
        self._interval=self.MIN_INTERVAL;self._clean_streak=0
        self._disk_search=None;self._disk_dirty=False;self._disk_lock=threading.Lock()
        self._last_429_log=0.0
        self._app_index=None;self._app_index_info={'available':False,'source':'none','apps':0,'keys':0,'error':''}
        self._app_index_lock=threading.Lock()
        self._app_index_failed_at=0.0;self._app_index_retry_at=0.0
        self._app_index_failure_kind='';self._app_index_failure_error=''
        self._runtime_app_rows=[]


__all__=['SteamStoreMetadata','StoreRateLimited']
