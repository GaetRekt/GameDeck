import os
import re
import shutil
import ssl
import subprocess
import tempfile
import time
import socket
import urllib.error
import urllib.request
from pathlib import Path

COMMON_CA_FILES = (
    "/etc/ssl/certs/ca-certificates.crt",   # Arch/CachyOS/Debian
    "/etc/ssl/cert.pem",
    "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
)

def ca_bundle():
    env = os.environ.get("SSL_CERT_FILE")
    if env and Path(env).is_file():
        return env
    try:
        p = ssl.get_default_verify_paths().cafile
        if p and Path(p).is_file():
            return p
    except Exception:
        pass
    for p in COMMON_CA_FILES:
        if Path(p).is_file():
            return p
    return ""

def tls_status():
    return {
        "ca_bundle": ca_bundle(),
        "curl": shutil.which("curl") or "",
    }

def _is_cert_error(exc):
    reason = getattr(exc, "reason", None)
    if isinstance(reason, ssl.SSLCertVerificationError):
        return True
    s = str(exc).lower()
    return "certificate_verify_failed" in s or "certificate verify failed" in s or "unable to get local issuer certificate" in s



def _curl_secret_config(url, headers, body=None):
    from .secure_fetch_transport import curl_secret_config
    return curl_secret_config(url, headers, body)

def _cleanup_curl_secret_files(*paths):
    from .secure_fetch_transport import cleanup_curl_secret_files
    return cleanup_curl_secret_files(*paths)

def _urllib_download(url, target, *, headers, timeout, max_bytes, progress=None, cancel_scope=None):
    from .secure_fetch_transport import urllib_download
    return urllib_download(url, target, headers=headers, timeout=timeout, max_bytes=max_bytes, progress=progress, ca_bundle_func=ca_bundle, **({} if cancel_scope is None else {'cancel_scope':cancel_scope}))


def _https_urlopen(req, *, timeout, context, cancel_scope=None):
    from .secure_fetch_transport import https_urlopen
    return https_urlopen(req,timeout=timeout,context=context,cancel_scope=cancel_scope)

def _curl_download(url, target, *, headers, timeout, max_bytes, progress=None):
    from .secure_fetch_transport import curl_download
    return curl_download(url, target, headers=headers, timeout=timeout, max_bytes=max_bytes, progress=progress, ca_bundle_func=ca_bundle)

def _curl_retryable(exc):
    # HTTP status errors are authoritative server responses; retrying them with a
    # different client can hide access-policy problems. Network/TLS failures are
    # transport failures and may legitimately differ between Decky Python and curl.
    if isinstance(exc, urllib.error.HTTPError):
        return False
    return _is_cert_error(exc) or isinstance(exc, (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, OSError))

def download_https(url, target, *, headers=None, timeout=30, max_bytes=256*1024*1024, progress=None, cancel_scope=None):
    from .secure_fetch_download import download_https_impl
    return download_https_impl(__import__(__name__, fromlist=['*']), url, target, headers=headers, timeout=timeout, max_bytes=max_bytes, progress=progress, cancel_scope=cancel_scope)


def fetch_bytes(url, *, headers=None, timeout=30, max_bytes=32*1024*1024, cancel_scope=None):
    from .secure_fetch_download import fetch_bytes_impl
    return fetch_bytes_impl(__import__(__name__, fromlist=['*']), url, headers=headers, timeout=timeout, max_bytes=max_bytes, cancel_scope=cancel_scope)


def fetch_json(url, *, headers=None, timeout=30, max_bytes=32*1024*1024, cancel_scope=None):
    from . import github_releases
    if github_releases.is_api(url):   # GitHub's API through its ETag and its quota's pause, whoever asks
        if cancel_scope is not None:cancel_scope.check()
        return github_releases.fetch_json(url, timeout=min(float(timeout or 15), 30.0), max_bytes=max_bytes)
    from .secure_fetch_json import fetch_json_impl
    return fetch_json_impl(__import__(__name__, fromlist=['*']), url, headers=headers, timeout=timeout, max_bytes=max_bytes, cancel_scope=cancel_scope)


def fetch_json_large(url, *, headers=None, timeout=60, max_bytes=128*1024*1024, progress=None, element_hook=None, validators=None):
    """Disk-backed, stream-parsed JSON fetch for large remote catalogues.

    The transfer is still hard-capped by ``max_bytes``. Keeping the payload on disk
    until parsing avoids the extra full-size ``bytes`` copy created by ``fetch_json``.
    """
    from .secure_fetch_catalog import fetch_json_large_impl
    return fetch_json_large_impl(__import__(__name__, fromlist=['*']), url, headers=headers, timeout=timeout, max_bytes=max_bytes,
                                 progress=progress, element_hook=element_hook, validators=validators)


def fetch_json_request(url, *, method="GET", payload=None, headers=None, timeout=30, max_bytes=32*1024*1024, raw=None, cancel_scope=None):
    from .secure_fetch_json import fetch_json_request_impl
    return fetch_json_request_impl(__import__(__name__, fromlist=['*']), url, method=method, payload=payload, headers=headers, timeout=timeout, max_bytes=max_bytes, raw=raw, cancel_scope=cancel_scope)
