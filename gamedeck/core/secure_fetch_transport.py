"""Low-level HTTPS transports used by secure_fetch's compatibility facade."""
from __future__ import annotations

import os, re, shutil, ssl, subprocess, tempfile, time
import urllib.error
import urllib.request
from pathlib import Path
from .network_redirect import HTTPSOnlyRedirect, ensure_redirect_target
from .redaction import redact_text;from .i18n import tr
from .process_env import host_env
from .cancellable_https import https_urlopen
from .gsh_api_diagnostics import response_facts
# Past its budget a body goes on only at this pace: a few bytes every 15 s held a pooled worker for ever.
MIN_BODY_RATE = 32 * 1024

def curl_cfg_quote(value):
    s = str(value)
    if any(ch in s for ch in ("\x00", "\r", "\n")):
        raise ValueError(tr("Valeur HTTP invalide (retour ligne/NUL refusé)", 'Invalid HTTP value (line break/NUL refused)'))
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

def curl_secret_config(url, headers, body=None):
    cfg_fd, cfg_name = tempfile.mkstemp(prefix=".gamedeck-curl-", suffix=".conf")
    body_name = None
    try:
        os.fchmod(cfg_fd, 0o600)
        lines = [f"url = {curl_cfg_quote(url)}"]
        for key, value in dict(headers or {}).items():
            key = str(key)
            if not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+", key):
                raise ValueError(tr("Nom de header HTTP invalide", 'Invalid HTTP header name'))
            lines.append(f"header = {curl_cfg_quote(f'{key}: {value}')}")
        if body is not None:
            body_fd, body_name = tempfile.mkstemp(prefix=".gamedeck-curl-", suffix=".body")
            try:
                os.fchmod(body_fd, 0o600)
                with os.fdopen(body_fd, "wb") as bf:
                    bf.write(bytes(body)); bf.flush(); os.fsync(bf.fileno())
            except BaseException:
                try: os.close(body_fd)
                except OSError: pass
                raise
            lines.append(f"data-binary = {curl_cfg_quote('@' + body_name)}")
        with os.fdopen(cfg_fd, "w", encoding="utf-8") as cf:
            cf.write("\n".join(lines) + "\n"); cf.flush(); os.fsync(cf.fileno())
        return Path(cfg_name), (Path(body_name) if body_name else None)
    except BaseException:
        try: os.close(cfg_fd)
        except OSError: pass
        for name in (cfg_name, body_name):
            if name:
                try: Path(name).unlink(missing_ok=True)
                except OSError: pass
        raise

def cleanup_curl_secret_files(*paths):
    for path in paths:
        if path:
            try: Path(path).unlink(missing_ok=True)
            except OSError: pass

def urllib_download(url, target, *, headers, timeout, max_bytes, progress=None, ca_bundle_func, cancel_scope=None):
    cafile = ca_bundle_func(); ctx = ssl.create_default_context(cafile=cafile or None)
    req = urllib.request.Request(url, headers=headers); done = 0; started = time.monotonic(); budget = max(1.0, float(timeout or 1))
    with https_urlopen(req,timeout=timeout,context=ctx,**({} if cancel_scope is None else {'cancel_scope':cancel_scope})) as r, open(target, "wb") as out:
        from .atomic_io import take_folder_owner; take_folder_owner(target, out.fileno())   # Owned as its folder
        total = int(r.headers.get("Content-Length") or 0)
        if total > max_bytes:
            raise RuntimeError(tr("Téléchargement anormalement volumineux, abandon", 'Download too large, aborted'))
        read = getattr(r, 'read1', None) or r.read; shown = 0   # one socket read at most: read(n) waits for all n bytes
        while True:
            if cancel_scope is not None:cancel_scope.check()
            if time.monotonic() - started > budget + done / MIN_BODY_RATE: raise TimeoutError(tr(f'Téléchargement HTTPS trop lent : moins de 32 Ko/s au-delà de {int(budget)} s', f'HTTPS download too slow: under 32 KB/s past {int(budget)} s'))
            chunk = read(256 * 1024)
            if cancel_scope is not None:cancel_scope.check()
            if not chunk: break
            done += len(chunk)
            if done > max_bytes: raise RuntimeError(tr("Téléchargement anormalement volumineux, abandon", 'Download too large, aborted'))
            out.write(chunk)
            if progress and done - shown >= 1024 * 1024: progress(done, total); shown = done   # as often as before
        if progress and shown != done: progress(done, total)
        if total and done != total: raise RuntimeError(tr(f"Téléchargement HTTPS incomplet : {done}/{total} octets reçus", f'Incomplete HTTPS download: {done}/{total} bytes received'))
        validators = {k: str(r.headers.get(h) or "")[:256] for k, h in (("etag", "ETag"), ("last_modified", "Last-Modified")) if r.headers.get(h)}
        diagnostic = response_facts(r.headers)
        status = getattr(r, 'status', 200)
    return {"backend": "urllib", "ca_bundle": cafile, "bytes": done, "status": status, "gsh_diagnostic": diagnostic, **validators}
def curl_download(url, target, *, headers, timeout, max_bytes, progress=None, ca_bundle_func):
    curl = shutil.which("curl")
    if not curl: raise RuntimeError(tr("curl système introuvable", 'System curl not found'))
    cafile = ca_bundle_func(); budget = max(1.0, float(timeout or 1)); connect = max(1, min(10, int(budget)))
    cfg = body_cfg = None
    try:
        cfg, body_cfg = curl_secret_config(url, headers)
        # urllib already follows redirects under GameDeck's per-hop trust policy.
        # The curl fallback is deliberately single-hop: letting curl follow redirects
        # would make intermediate public→LAN hops invisible until after the request.
        cmd = [curl, "-q", "--fail", "--silent", "--show-error", "--proto", "=https", "--tlsv1.2", "--connect-timeout", str(connect), "--max-time", str(max(1, int(budget + 0.999))), "--max-filesize", str(int(max_bytes)), "--write-out", "%{http_code}\n%{url_effective}\n%{remote_ip}", "--config", str(cfg)]
        if cafile: cmd += ["--cacert", cafile]
        cmd += ["--output", str(target)]
        if progress: progress(1, 0)
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=max(3, float(timeout or 1) + 3), env=host_env())
        if r.returncode != 0: raise RuntimeError(redact_text((r.stderr or r.stdout or f"curl code {r.returncode}").strip()))
        meta=(r.stdout or '').splitlines()
        status=int(meta[0].strip()) if meta and meta[0].strip().isdigit() else 0
        effective=meta[1].strip() if len(meta)>1 else url;remote=meta[2].strip() if len(meta)>2 else ''
        if 300<=status<400:
            try:Path(target).unlink(missing_ok=True)
            except OSError:pass
            if status==304:raise urllib.error.HTTPError(url,304,'Not Modified',None,None)  # Conditional refresh
            raise RuntimeError(tr('Redirection HTTPS refusée par le téléchargement de secours sécurisé ; utiliser l’URL finale ou laisser urllib la résoudre', 'HTTPS redirect refused by the secure backup download; use the final URL or let urllib resolve it'))
        ensure_redirect_target(url,effective,remote_ip=remote)
    finally: cleanup_curl_secret_files(cfg, body_cfg)
    size = Path(target).stat().st_size if Path(target).exists() else 0
    if size > max_bytes:
        try: Path(target).unlink()
        except OSError: pass
        raise RuntimeError(tr("Téléchargement anormalement volumineux, abandon", 'Download too large, aborted'))
    if size: from .atomic_io import take_folder_owner; take_folder_owner(target)   # Curl wrote it as root
    if progress: progress(size, size)
    return {"backend": "curl", "ca_bundle": cafile, "bytes": size, "effective_url": effective, "status": status}
