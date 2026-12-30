"""Owned HTTPS header waits; no global socket patch or change to request deadlines.

The scope interrupts sockets only between completed TLS connect and response headers.
DNS, TLS handshakes, response bodies and curl remain outside this targeted guarantee.
"""
import asyncio
import http.client
import socket
import threading
import urllib.request
from .network_redirect import HTTPSOnlyRedirect
from .i18n import tr


class RequestCancelled(asyncio.CancelledError):
    pass


class RequestScope:
    def __init__(self):
        self._lock = threading.RLock()
        self._stopped = False
        self._sockets = set()

    def check(self):
        with self._lock:
            if self._stopped:raise RequestCancelled(tr('Le Catalogue en cours d’arrêt', 'The Catalog is shutting down'))

    def bind(self, sock):
        with self._lock:
            self.check()
            self._sockets.add(sock)

    def unbind(self, sock):
        # Owners unregister before close, serialized against stop: no numeric FD reuse.
        with self._lock:self._sockets.discard(sock)

    @property
    def active_count(self):
        with self._lock:return len(self._sockets)

    def stop(self):
        with self._lock:
            self._stopped = True
            for sock in self._sockets:
                # SSLSocket.shutdown also mutates its SSL object. Wake the underlying
                # socket without racing that mutation against the worker's SSL read.
                try:socket.socket.shutdown(sock, socket.SHUT_RDWR)
                except OSError:pass


class ScopedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, *args, cancel_scope, **kwargs):
        self._scope, self._tracked = cancel_scope, None
        super().__init__(*args, **kwargs)

    def connect(self):
        try:
            self._scope.check()
            super().connect()
            self._scope.bind(self.sock)
            self._tracked = self.sock
        except BaseException:
            self.close()
            raise

    def _detach(self):
        self._scope.unbind(self._tracked)
        self._tracked = None

    def getresponse(self):
        response = None
        try:
            self._scope.check()
            response = super().getresponse()
            self._scope.check()
            return response
        except BaseException:
            if response is not None:response.close()
            self.close()
            raise
        finally:self._detach()

    def close(self):
        self._detach()
        super().close()


class ScopedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, *, context, cancel_scope):
        super().__init__(context=context)
        self._scope = cancel_scope

    def https_open(self, req):
        def connection(*args, **kwargs):
            return ScopedHTTPSConnection(*args, cancel_scope=self._scope, **kwargs)
        kwargs = {'context': self._context}
        if hasattr(self, '_check_hostname'):kwargs['check_hostname'] = self._check_hostname
        return self.do_open(connection, req, **kwargs)


def https_urlopen(req, *, timeout, context, cancel_scope=None):
    handler=urllib.request.HTTPSHandler(context=context) if cancel_scope is None else ScopedHTTPSHandler(context=context,cancel_scope=cancel_scope)
    opener=urllib.request.build_opener(HTTPSOnlyRedirect(getattr(req,'full_url','')),handler)
    return opener.open(req,timeout=timeout)
