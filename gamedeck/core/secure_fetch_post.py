"""Whether a POST may be sent again by curl after urllib failed.

A POST that urllib gave up on after its share of the time (8.7 s of 15) went again through curl: Real-Debrid's
« addMagnet » or GoFile's guest account could be made twice, and GameDeck knew only the second. A POST now has the whole
time in urllib and goes to curl only when urllib failed before anything was sent: the name not found, the connection
refused, the TLS handshake. A time-out, a reset or a read error may come after the server took the request: never again.
"""
import socket
import ssl
import urllib.error


def may_send_again(method, exc):
    if str(method or 'GET').upper() != 'POST':
        return True
    reason = exc.reason if isinstance(exc, urllib.error.URLError) and not isinstance(exc, urllib.error.HTTPError) else None
    return isinstance(reason, (ssl.SSLError, ConnectionRefusedError, socket.gaierror))
