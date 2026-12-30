"""Bounded disk-backed JSON fetch for large game catalogue documents."""
from __future__ import annotations

import json
import os
import tempfile
import urllib.error
from pathlib import Path

from .json_stream import load_json_file
from .secure_fetch_dirs import conditional_headers, download_dir
from .redaction import redact_text;from .i18n import tr

def fetch_json_large_impl(api, url, *, headers=None, timeout=60, max_bytes=128 * 1024 * 1024, progress=None,
                          element_hook=None, validators=None):
    """Download a large catalogue to a bounded temporary file, then parse it as a stream.

    ``validators`` (``etag`` / ``last_modified`` from a previous answer) make the request
    conditional: an unchanged catalogue returns ``(None, {'not_modified': True})`` without
    any transfer.  ``element_hook`` is forwarded to :func:`json_stream.load_json_file`.
    """
    fd, name = tempfile.mkstemp(prefix='.gamedeck-catalog-', suffix='.json', dir=download_dir())
    os.close(fd)
    tmp = Path(name)
    meta = {}
    try:
        try:
            def on_download(done, total):
                if progress:
                    try: progress({'phase':'download','bytes_done':int(done or 0),'bytes_total':int(total or 0)})
                    except Exception: pass
            meta = api.download_https(
                url, tmp, headers=conditional_headers(headers, validators), timeout=timeout, max_bytes=max_bytes, progress=on_download
            )
        except urllib.error.HTTPError as exc:
            if exc.code == 304 and validators:
                return None, {'not_modified': True, 'status': 304, 'bytes': 0, **{k: v for k, v in validators.items() if v}}
            raise
        except RuntimeError as exc:
            if 'volumineux' in str(exc).casefold() or 'too large' in str(exc).casefold():
                mib = max(1, int(max_bytes) // (1024 * 1024))
                raise RuntimeError(
                    tr(f'Catalogue plus grand que la limite de sécurité de {mib} Mo', f'Catalog above the safety limit of {mib} MB')
                ) from exc
            raise
        try:
            try:
                size = tmp.stat().st_size
            except OSError:
                size = int((meta or {}).get('bytes') or 0)
            if progress:
                try: progress({'phase':'parsing','bytes_done':size,'bytes_total':size})
                except Exception: pass
            # Streamed parse — never the whole document as one decoded string.
            doc = load_json_file(tmp, encoding='utf-8-sig', max_bytes=max_bytes, element_hook=element_hook)
            if progress:
                try: progress({'phase':'parsed','bytes_done':size,'bytes_total':size})
                except Exception: pass
            return doc, meta
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            try:
                with tmp.open('rb') as fh:preview=fh.read(1024).decode('utf-8',errors='replace')
                preview=' '.join(preview[:180].replace('\x00','').split())
            except OSError:
                preview = ''
            backend = str((meta or {}).get('backend') or 'HTTPS')
            try:
                size = tmp.stat().st_size
            except OSError:
                size = 0
            preview = redact_text(preview)
            suffix = ': ' + preview if preview else ''
            raise RuntimeError(
                tr(f'Réponse reçue via {backend}, mais illisible ({size} octets){suffix}', f'Answer received through {backend}, but unreadable ({size} bytes){suffix}')
            ) from exc
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
