"""Download orchestration for :mod:`gamedeck.core.secure_fetch`."""
from __future__ import annotations

import time
import urllib.error
from .redaction import redact_text
from .cancellable_https import RequestCancelled
from pathlib import Path
from .i18n import tr


def download_https_impl(api, url, target, *, headers=None, timeout=30, max_bytes=256 * 1024 * 1024, progress=None, cancel_scope=None):
    if not str(url).lower().startswith('https://'):
        raise ValueError(tr('Seules les URL HTTPS sont acceptées', 'Only HTTPS URLs are accepted'))
    if any(ord(ch) <= 0x20 or ord(ch) == 0x7f for ch in str(url)):  # InvalidURL would echo the signed query
        raise ValueError(tr('URL HTTPS invalide (espace ou caractère de contrôle)', 'Invalid HTTPS URL (space or control character)'))
    target = Path(target)
    headers = dict(headers or {})
    started = time.monotonic()
    budget = max(1.0, float(timeout or 1))
    curl_available = bool(api.shutil.which('curl'))
    first_budget = budget if not curl_available else min(budget, max(2.5, budget * 0.58))
    scope_args={} if cancel_scope is None else {'cancel_scope':cancel_scope}
    if cancel_scope is not None:cancel_scope.check()
    try:
        return api._urllib_download(
            url, target, headers=headers, timeout=first_budget,
            max_bytes=max_bytes, progress=progress, **scope_args,
        )
    except (Exception, RequestCancelled) as first:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        if cancel_scope is not None:cancel_scope.check()
        if isinstance(first, urllib.error.HTTPError) and first.code == 403:
            server = str((first.headers or {}).get('Server') or '')
            cloudflare = 'cloudflare' in server.casefold()
            raise RuntimeError(tr(
                f"HTTP 403: accès refusé par {'Cloudflare' if cloudflare else 'le serveur distant'}. Le TLS fonctionne, mais cette URL "
                "n'autorise pas les clients directs/non-navigateur. Utiliser une URL JSON "
                'raw/API directement accessible ou un miroir de confiance.',
                f"HTTP 403: access refused by {'Cloudflare' if cloudflare else 'the remote server'}. TLS works, but this URL "
                'does not allow direct/non-browser clients. Use a raw/API JSON URL that is directly reachable or a mirror you control.')
            ) from first
        if not api._curl_retryable(first):
            raise
        remaining = budget - (time.monotonic() - started)
        if remaining < 0.75:
            raise RuntimeError(tr(f'Délai HTTPS dépassé après {int(round(budget))} s ({redact_text(first)})', f'HTTPS time limit reached after {int(round(budget))} s ({redact_text(first)})')) from first
        try:
            result=api._curl_download(
                url, target, headers=headers, timeout=remaining,
                max_bytes=max_bytes, progress=progress,
            )
            if cancel_scope is not None:cancel_scope.check()
            return result
        except urllib.error.HTTPError:
            raise   # 304 answer to a conditional refresh (curl fallback), not a failure
        except (Exception, RequestCancelled) as second:
            try:
                target.unlink(missing_ok=True)
            except OSError:
                pass
            if cancel_scope is not None:cancel_scope.check()
            ca = api.ca_bundle() or tr('aucun bundle CA détecté', 'no CA bundle found')
            kind = 'TLS' if api._is_cert_error(first) else 'HTTPS'
            raise RuntimeError(
                tr(f'Échec {kind} Python ({redact_text(first)}); fallback curl ({redact_text(second)}). Bundle CA: {ca}.',
                   f'Python {kind} failed ({redact_text(first)}); curl fallback ({redact_text(second)}). CA bundle: {ca}.')
            ) from second


def fetch_bytes_impl(api, url, *, headers=None, timeout=30, max_bytes=32 * 1024 * 1024, cancel_scope=None):
    import os
    import tempfile

    fd, name = tempfile.mkstemp(prefix='.gamedeck-fetch-')
    os.close(fd)
    tmp = Path(name)
    try:
        meta = api.download_https(
            url, tmp, headers=headers or {}, timeout=timeout, max_bytes=max_bytes,
            **({} if cancel_scope is None else {'cancel_scope':cancel_scope})
        )
        return tmp.read_bytes(), meta
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
