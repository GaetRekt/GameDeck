"""Per-provider resolver lifetime, shared by synchronous worker threads and unload."""
import threading
from ..core.cancellable_https import RequestScope
from ..core.runtime_metrics import count

_LOCK = threading.Lock()


def resolver_scope(provider):
    with _LOCK:
        scope = provider.__dict__.get('_gsh_http_scope')
        if scope is None:
            scope = provider._gsh_http_scope = RequestScope()
            if provider.__dict__.get('_gsh_http_stopping'):scope.stop()
        return scope


def stop_resolver(provider):
    with _LOCK:
        provider._gsh_http_stopping = True
        scope = provider.__dict__.get('_gsh_http_scope')
    if scope is not None:
        active = scope.active_count
        count('gsh.shutdown.header_waits', active)
        scope.stop()
        return active
    return 0
