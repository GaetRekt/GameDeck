"""TLS trust for GameDeck's own HTTPS downloads.

Two real-world failures produced ``CERTIFICATE_VERIFY_FAILED: unable to get local issuer
certificate`` on direct downloads:

1. Decky's embedded Python resolves OpenSSL's *compiled-in* default CA paths, which do not
   exist on CachyOS/Bazzite/SteamOS. :mod:`secure_fetch` already located the system bundle,
   but the direct-download path (urllib + the redirect pre-flight before aria2c) used the
   bare default context, so it trusted nothing.
2. Many file hosts serve only their leaf certificate and omit the intermediate. Browsers
   download the missing intermediate from the certificate's AIA "CA Issuers" URL; OpenSSL
   does not.

:func:`https_context` always loads the system bundle. :func:`open_verified` retries once,
on a missing-issuer failure only, with intermediates fetched from AIA. Those certificates
are **never trust anchors**: self-signed certificates are rejected and
``VERIFY_X509_PARTIAL_CHAIN`` is cleared, so OpenSSL must still verify signatures up to a
self-signed root of the system bundle, with hostname checking unchanged. A malicious AIA
URL can therefore not make an untrusted server pass.
"""
from __future__ import annotations

import os
import socket
import ssl
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request

from .secure_fetch import ca_bundle

AIA_MAX_BYTES = 64 * 1024
AIA_MAX_DEPTH = 3
AIA_TIMEOUT = 10
_CACHE: dict[str, str] = {}          # "host:port" -> PEM intermediates found through AIA
_VERIFIED: set[str] = set()          # hosts whose AIA intermediates completed a verified handshake
_LOCK = threading.Lock()

# OpenSSL X509_V_ERR_UNABLE_TO_GET_ISSUER_CERT (2) / ..._LOCALLY (20)
_MISSING_ISSUER_CODES = {2, 20}


def _hostport(url: str) -> tuple[str, int]:
    p = urllib.parse.urlsplit(str(url or ''))
    return (p.hostname or '').lower(), int(p.port or 443)


def _key(url: str) -> str:
    host, port = _hostport(url)
    return f'{host}:{port}' if host else ''


def _intermediates_for(keys) -> str:
    # Per host, never pooled across sites: a hostile site's AIA certificate must not be
    # able to shadow (same subject name) the intermediates used for other hosts.
    with _LOCK:
        return ''.join(_CACHE.get(k, '') for k in keys)


def https_context(extra_pem: str = '') -> ssl.SSLContext:
    """Verified client context on the system CA bundle (+ AIA intermediates, never anchors)."""
    bundle = ca_bundle()
    ctx = ssl.create_default_context(cafile=bundle or None)
    if extra_pem:
        flag = getattr(ssl, 'VERIFY_X509_PARTIAL_CHAIN', 0)
        if flag:
            ctx.verify_flags &= ~flag
        ctx.load_verify_locations(cadata=extra_pem)
    return ctx


def _cert_error(exc: BaseException) -> ssl.SSLCertVerificationError | None:
    cur: BaseException | None = exc
    for _ in range(6):
        if cur is None:
            return None
        if isinstance(cur, ssl.SSLCertVerificationError):
            return cur
        nxt = getattr(cur, 'reason', None)
        cur = nxt if isinstance(nxt, BaseException) else (cur.__cause__ or cur.__context__)
    return None


def is_cert_error(exc: BaseException) -> bool:
    if _cert_error(exc) is not None:
        return True
    text = str(exc).lower()
    return 'certificate_verify_failed' in text or 'certificate verify failed' in text


def is_missing_issuer(exc: BaseException) -> bool:
    err = _cert_error(exc)
    if err is not None and getattr(err, 'verify_code', None) in _MISSING_ISSUER_CODES:
        return True
    return 'unable to get local issuer certificate' in str(exc).lower() or 'unable to get issuer certificate' in str(exc).lower()


def _decode(der: bytes) -> dict:
    decode = getattr(getattr(ssl, '_ssl', None), '_test_decode_cert', None)
    if decode is None:
        return {}
    fd, path = tempfile.mkstemp(suffix='.pem')
    try:
        with os.fdopen(fd, 'w') as fh:
            fh.write(ssl.DER_cert_to_PEM_cert(der))
        return decode(path) or {}
    except Exception:
        return {}
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _peer_der(host: str, port: int, timeout: float) -> bytes:
    probe = ssl.create_default_context()
    probe.check_hostname = False
    probe.verify_mode = ssl.CERT_NONE        # only to *read* the leaf; nothing is trusted here
    with socket.create_connection((host, port), timeout=timeout) as raw:
        with probe.wrap_socket(raw, server_hostname=host) as tls:
            return tls.getpeercert(binary_form=True) or b''


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # AIA objects are fetched as-is
        return None


def _fetch_issuer(origin: str, url: str, timeout: float) -> bytes:
    from .network_redirect import _zone
    parts = urllib.parse.urlsplit(url)
    # AIA "CA Issuers" URLs are normally plain HTTP (the certificate is then verified by
    # signature, not by transport). Same trust-zone rule as redirects: a public site may
    # not send the privileged backend to loopback/LAN addresses.
    if parts.scheme.lower() not in {'http', 'https'} or not parts.hostname or parts.username or parts.password:
        return b''
    src, dst = _zone(origin), _zone(url)
    if dst == 'unknown' or (src == 'public' and dst in {'local', 'mixed'}):
        return b''
    handlers = [_NoRedirect()]
    if url.lower().startswith('https://'):
        handlers.append(urllib.request.HTTPSHandler(context=https_context()))
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={'User-Agent': 'GameDeck/2.2'})
    with opener.open(req, timeout=timeout) as response:
        data = response.read(AIA_MAX_BYTES + 1)
    if len(data) > AIA_MAX_BYTES:
        return b''
    if b'-----BEGIN CERTIFICATE-----' in data:
        try:
            text = data.decode('ascii', 'replace')
            block = text[text.index('-----BEGIN CERTIFICATE-----'):text.index('-----END CERTIFICATE-----') + 25]
            return ssl.PEM_cert_to_DER_cert(block)
        except (ValueError, IndexError):
            return b''
    return data if data[:1] == b'\x30' else b''      # DER SEQUENCE; PKCS#7 bundles unsupported


def missing_intermediates(url: str, *, timeout: float = AIA_TIMEOUT) -> str:
    """Return PEM intermediates for ``url``'s host from AIA, or '' (cached per host)."""
    host, port = _hostport(url)
    if not host:
        return ''
    key = f'{host}:{port}'
    with _LOCK:
        if key in _CACHE:
            return _CACHE[key]
    origin = f'https://{host}:{port}/'
    pems: list[str] = []
    try:
        der = _peer_der(host, port, timeout)
        for _ in range(AIA_MAX_DEPTH):
            info = _decode(der)
            urls = [str(u) for u in (info.get('caIssuers') or ()) if str(u).lower().startswith(('http://', 'https://'))]
            issuer = b''
            for candidate in urls[:2]:
                try:
                    issuer = _fetch_issuer(origin, candidate, timeout)
                except (OSError, urllib.error.URLError, ValueError):
                    issuer = b''
                if issuer:
                    break
            if not issuer:
                break
            meta = _decode(issuer)
            if not meta or meta.get('subject') == meta.get('issuer'):
                break            # self-signed / unreadable: never added (would become a trust anchor)
            pems.append(ssl.DER_cert_to_PEM_cert(issuer))
            der = issuer
    except (OSError, ssl.SSLError, ValueError):
        pems = []
    pem = ''.join(pems)
    with _LOCK:
        _CACHE[key] = pem
    return pem


def host_needs_intermediates(url: str) -> bool:
    with _LOCK:
        return _key(url) in _VERIFIED


def open_verified(build_opener, req: urllib.request.Request, *, timeout: float, failed_url=None):
    """Open ``req`` with ``build_opener(ctx)``; on a missing issuer, retry with that host's AIA intermediates.

    ``failed_url`` returns the URL being fetched when the error happened (a redirect
    target), so a CDN's intermediates are fetched for the CDN. Only the hosts of this
    request contribute certificates, and a host is marked as needing them only once a
    verified handshake succeeded with them.
    """
    keys: list[str] = []
    first = _key(getattr(req, 'full_url', ''))
    with _LOCK:
        if first in _VERIFIED:
            keys.append(first)
    for attempt in range(3):
        try:
            response = build_opener(https_context(_intermediates_for(keys))).open(req, timeout=timeout)
        except (urllib.error.URLError, ssl.SSLError) as exc:
            if attempt == 2 or not is_missing_issuer(exc):
                raise
            target = (failed_url() if callable(failed_url) else '') or getattr(req, 'full_url', '')
            key = _key(target)
            if not key or key in keys:
                raise
            if not missing_intermediates(target, timeout=min(AIA_TIMEOUT, max(1.0, float(timeout or 1)))):
                raise
            keys.append(key)
            continue
        with _LOCK:
            _VERIFIED.update(k for k in keys if _CACHE.get(k))
        return response


def aria2_tls_args(url: str, final_url: str = '') -> list[str] | None:
    """aria2c TLS options: the system bundle (static/managed builds do not know the distro
    store). ``None`` when the host needed AIA intermediates: urllib carries them, aria2c
    would fail, so the caller downloads with urllib instead."""
    if host_needs_intermediates(url) or (final_url and host_needs_intermediates(final_url)):
        return None
    bundle = ca_bundle()
    return [f'--ca-certificate={bundle}'] if bundle else []


def describe_tls_error(exc: BaseException, url: str = '') -> str:
    """French, actionable message for certificate failures ('' when not a TLS error)."""
    if not is_cert_error(exc):
        return ''
    host, _ = _hostport(url)
    where = f' de {host}' if host else ''
    err = _cert_error(exc)
    code = getattr(err, 'verify_code', None)
    text = str(exc).lower()
    if code in _MISSING_ISSUER_CODES or 'issuer certificate' in text:
        reason = ('chaîne de certificats incomplète côté serveur, ou magasin de certificats système '
                  f'introuvable (magasin utilisé : {ca_bundle() or "aucun"})')
    elif code == 10 or 'expired' in text:
        reason = 'certificat expiré (vérifier aussi la date et l’heure de la console)'
    elif code in {18, 19} or 'self-signed' in text or 'self signed' in text:
        reason = 'certificat auto-signé, non reconnu'
    elif code == 62 or 'hostname mismatch' in text or "doesn't match" in text:
        reason = 'le certificat ne correspond pas à ce nom de domaine'
    else:
        reason = 'certificat non vérifiable'
    return f'Certificat HTTPS{where} refusé : {reason}. Téléchargement arrêté par sécurité.'


__all__ = [
    'aria2_tls_args', 'https_context', 'open_verified', 'missing_intermediates', 'host_needs_intermediates',
    'is_cert_error', 'is_missing_issuer', 'describe_tls_error',
]
