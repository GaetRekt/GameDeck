"""JSON helpers sharing secure_fetch's TLS/curl compatibility surface."""
from __future__ import annotations

import json
import time
import urllib.error
from .gil_friendly import cooperative_json_loads
from .network_redirect import ensure_redirect_target
from .redaction import redact_text
from .process_env import host_env
from .gsh_api_diagnostics import response_facts, curl_response_facts, CURL_HEADER_FORMAT
from .i18n import tr
from .secure_fetch_post import may_send_again


def fetch_json_impl(api, url, *, headers=None, timeout=30, max_bytes=32 * 1024 * 1024, cancel_scope=None):
    data, meta = api.fetch_bytes(url, headers=headers or {}, timeout=timeout, max_bytes=max_bytes, **({} if cancel_scope is None else {'cancel_scope':cancel_scope}))
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = data.decode('utf-8', errors='replace')
    try:
        return cooperative_json_loads(text), meta
    except (json.JSONDecodeError, ValueError) as exc:
        preview = redact_text(' '.join(text[:180].replace('\x00', '').split()))
        backend = str((meta or {}).get('backend') or 'HTTPS')
        suffix = ': ' + preview if preview else ''
        raise RuntimeError(
            tr(f'Réponse reçue via {backend}, mais illisible ({len(data)} octets){suffix}', f'Answer received through {backend}, but unreadable ({len(data)} bytes){suffix}')
        ) from exc


def fetch_json_request_impl(api, url, *, method='GET', payload=None, headers=None, timeout=30, max_bytes=32 * 1024 * 1024, raw=None, cancel_scope=None):
    if not str(url).lower().startswith('https://'):
        raise ValueError(tr('Seules les URL HTTPS sont acceptées', 'Only HTTPS URLs are accepted'))
    if any(ord(ch) <= 0x20 or ord(ch) == 0x7f for ch in str(url)):  # InvalidURL would echo the signed query
        raise ValueError(tr('URL HTTPS invalide (espace ou caractère de contrôle)', 'Invalid HTTPS URL (space or control character)'))
    method = str(method or 'GET').upper()
    if method not in {'GET', 'POST'}:
        raise ValueError(tr('Méthode HTTP non prise en charge', 'HTTP method not supported'))
    body = bytes(raw) if raw is not None else (
        None if payload is None else json.dumps(payload, separators=(',', ':')).encode('utf-8')
    )
    hdr = dict(headers or {})
    hdr.setdefault('Accept', 'application/json')
    if body is not None:
        hdr.setdefault('Content-Type', 'application/json')

    cafile = api.ca_bundle()
    ctx = api.ssl.create_default_context(cafile=cafile or None)
    req = api.urllib.request.Request(url, data=body, headers=hdr, method=method)
    started = time.monotonic()
    budget = max(1.0, float(timeout or 1))
    curl = api.shutil.which('curl')
    first_budget = budget if not curl or method == 'POST' else min(budget, max(2.5, budget * 0.58))   # a POST is sent once
    scope_args={} if cancel_scope is None else {'cancel_scope':cancel_scope}
    if cancel_scope is not None:cancel_scope.check()
    try:
        with api._https_urlopen(req,timeout=first_budget,context=ctx,**scope_args) as response:
            if cancel_scope is not None:cancel_scope.check()
            data = response.read(max_bytes + 1)
            if cancel_scope is not None:cancel_scope.check()
            if len(data) > max_bytes:
                raise RuntimeError(tr('Réponse du serveur trop grande, abandon', 'The server’s answer is too large, stopped'))
            return cooperative_json_loads(data.decode('utf-8-sig')), {
                'backend': 'urllib', 'ca_bundle': cafile, 'bytes': len(data),
                'status': getattr(response, 'status', 200),
                'gsh_diagnostic': response_facts(getattr(response, 'headers', None)),
            }
    except Exception as first:
        if cancel_scope is not None:cancel_scope.check()
        if isinstance(first, urllib.error.HTTPError):
            raise
        if not api._curl_retryable(first) or not curl or not may_send_again(method, first):
            raise
        remaining = budget - (time.monotonic() - started)
        if remaining < 0.75:
            raise RuntimeError(tr(f'Délai HTTPS dépassé après {int(round(budget))} s ({redact_text(first)})', f'HTTPS time limit reached after {int(round(budget))} s ({redact_text(first)})')) from first
        connect = max(1, min(10, int(remaining)))
        cfg = body_cfg = None
        try:
            cfg, body_cfg = api._curl_secret_config(url, hdr, body)
            # Same redirect rule as file downloads: curl is a direct single-hop
            # compatibility fallback. Redirects are handled only by urllib, where each
            # target is validated before the next request is sent.
            cmd = [
                curl, '-q', '--fail', '--silent', '--show-error',
                '--proto', '=https', '--tlsv1.2',
                '--connect-timeout', str(connect), '--max-time', str(max(1, int(remaining + 0.999))),
                '--max-filesize', str(int(max_bytes)),
                '-X', method, '--write-out', '\n__GAMEDECK_CURL_META__%{http_code}\t%{url_effective}\t%{remote_ip}' + CURL_HEADER_FORMAT, '--config', str(cfg),
            ]
            if cafile:
                cmd += ['--cacert', cafile]
            result = api.subprocess.run(cmd, capture_output=True, timeout=max(3, float(remaining) + 3), env=host_env())
        finally:
            api._cleanup_curl_secret_files(cfg, body_cfg)
        raw=result.stdout or b'';marker=b'\n__GAMEDECK_CURL_META__';body_out,sep,meta=raw.rpartition(marker)
        fields=meta.decode(errors='replace').split('\t') if sep else []
        try:status=int((fields[0] if fields else '0').strip() or 0)
        except ValueError:status=0
        facts=curl_response_facts(fields[3:])
        if result.returncode != 0:
            msg = (result.stderr or (b'' if sep else raw) or b'curl failed').decode(errors='replace').strip()
            error = RuntimeError(redact_text(msg)); error.gsh_diagnostic = facts; error.code = status
            raise error
        if sep:
            effective=fields[1].strip() if len(fields)>1 and fields[1].strip() else url
            remote=fields[2].strip() if len(fields)>2 else ''
            if 300<=status<400:
                raise RuntimeError(tr('Redirection HTTPS refusée par le téléchargement de secours sécurisé', 'HTTPS redirect refused by the secure backup download'))
            ensure_redirect_target(url,effective,remote_ip=remote)
        else:
            status=200;body_out=raw
        if len(body_out) > max_bytes:
            raise RuntimeError(tr('Réponse du serveur trop grande, abandon', 'The server’s answer is too large, stopped'))
        return cooperative_json_loads(body_out.decode('utf-8-sig')), {
            'backend': 'curl', 'ca_bundle': cafile, 'bytes': len(body_out), 'status': status or 200, 'gsh_diagnostic': facts,
        }
