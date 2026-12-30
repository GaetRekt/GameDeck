"""Per-job installation trace, split out of torrent_state for the size budget."""
import json
import os
import shutil
import threading
import time
from pathlib import Path

from .redaction import redact_text
from .safety import safe_id
from .archive_signature import archive_format

TRACE_KEEP = 80            # steps kept per job
TRACE_COMPACT_BYTES = 96 * 1024
_TRACE_LOCK = threading.Lock()


def archive_engine_hint(path: Path):
    """Return the extractor GameDeck will use without changing extraction semantics."""
    import re
    import tarfile
    import zipfile
    low = path.name.lower()
    split_zip = False
    if low.endswith('.zip'):
        stem = path.stem.casefold()
        try:
            split_zip = any(re.fullmatch(re.escape(stem)+r'\.z\d{2,3}', x.name.casefold()) for x in path.parent.iterdir() if x.is_file())
        except OSError:
            split_zip = False
    try:
        if (low.endswith('.zip') or archive_format(path) == 'zip') and not split_zip and zipfile.is_zipfile(path):
            return 'python-zip'
        if tarfile.is_tarfile(path):
            return 'python-tar'
    except OSError:
        pass
    return shutil.which('7z') or shutil.which('7zz') or shutil.which('7za') or '7z-required'


class TorrentInstallTraceMixin:
    def _trace_install(self, jid, stage, message='', **fields):
        """Persist a bounded, redacted per-job installation trace and mirror it to logs.

        Paths are intentionally kept: support needs to know *where* an archive was
        extracted and *where* files were moved.  Arbitrary strings still pass through
        the central redactor so a provider accidentally handing us a signed URL cannot
        leak credentials into a diagnostic bundle.
        """
        try:
            return self._trace_install_unsafe(jid, stage, message, **fields)
        except Exception:  # a diagnostic must never fail an installation
            return None

    def _trace_install_unsafe(self, jid, stage, message='', **fields):
        now = int(time.time())
        event = {
            'ts': now,
            'stage': str(stage or 'install')[:64],
            'message': redact_text(message or '')[:500],
        }
        # When a certification run is active, every install step is
        # correlated to that run.  This does not affect lifecycle semantics and is
        # intentionally best-effort so diagnostics can never break an installation.
        try:
            cb = getattr(self, 'certification_run_id_cb', None)
            cert_run_id = str(cb() or '') if callable(cb) else ''
            if cert_run_id:
                event['cert_run_id'] = cert_run_id[:120]
        except Exception:
            pass
        for key, value in fields.items():
            name = str(key or '')[:64]
            if not name or value is None:
                continue
            if isinstance(value, Path):
                value = str(value)
            if isinstance(value, str):
                event[name] = redact_text(value)[:1200]
            elif isinstance(value, (int, float, bool)):
                event[name] = value
            elif isinstance(value, (list, tuple)):
                event[name] = [redact_text(str(x))[:300] for x in value[:40]]
            else:
                event[name] = redact_text(str(value))[:1200]

        self._trace_append(jid, event)

        details = ' '.join(
            f'{k}={v!r}' for k, v in event.items()
            if k not in {'ts', 'stage', 'message'} and v not in ('', [], None)
        )
        line = f"[install:{jid}] {event['stage']}"
        if event['message']:
            line += f" · {event['message']}"
        if details:
            line += f" · {details}"
        log = getattr(self, '_log', None)
        logs = getattr(self, 'logs', None)
        if callable(log):
            log('info', line)
        elif logs is not None and hasattr(logs, 'add'):
            logs.add('info', line)
        return event

    # One append-only JSONL file per job (install-traces/<job>.jsonl) instead of a
    # read-modify-write of the whole jobs store at every step (~20 full rewrites per
    # install, and the trace then travelled with every job row).
    def _trace_dir(self):
        store = getattr(self, 'store', None)
        raw = getattr(store, 'path', None) if store is not None else None
        if not raw:
            return None
        return Path(raw).parent / 'install-traces'

    def _trace_path(self, jid):
        root = self._trace_dir()
        return (root / f'{safe_id(str(jid or "job"))}.jsonl') if root else None

    def _trace_append(self, jid, event):
        path = self._trace_path(jid)
        if path is None:
            return
        line = json.dumps(event, ensure_ascii=False) + '\n'
        from .atomic_io import take_folder_owner
        with _TRACE_LOCK:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(path.parent, 0o700)
            except OSError:
                pass
            take_folder_owner(path.parent)   # install-traces takes the owner of the settings folder, as its files
            with open(path, 'a', encoding='utf-8', errors='backslashreplace') as fh:
                take_folder_owner(path, fh.fileno())
                fh.write(line)
            os.chmod(path, 0o600)
            if path.stat().st_size > TRACE_COMPACT_BYTES:
                keep = path.read_text(encoding='utf-8', errors='replace').splitlines()[-TRACE_KEEP:]
                tmp = path.with_suffix('.tmp')
                tmp.write_text('\n'.join(keep) + '\n', encoding='utf-8', errors='backslashreplace')
                os.chmod(tmp, 0o600)
                take_folder_owner(tmp)
                os.replace(tmp, path)
                os.chmod(path, 0o600)

    def install_trace_for(self, jid, limit=TRACE_KEEP, row=None):
        """Last ``limit`` steps of a job (file first, rows as a fallback)."""
        try:
            path = self._trace_path(jid)
            if path is not None and path.is_file():
                out = []
                for raw in path.read_text(encoding='utf-8', errors='replace').splitlines()[-int(limit):]:
                    try:
                        out.append(json.loads(raw))
                    except ValueError:
                        continue
                return out
        except OSError:
            pass
        return list((row or {}).get('install_trace') or [])[-int(limit):]

    def install_trace_summary(self, jid, row=None):
        last = (self.install_trace_for(jid, 1, row) or [{}])[-1]
        return {'stage': last.get('stage') or '', 'message': last.get('message') or '', 'at': int(last.get('ts') or 0)}

    def install_trace_count(self, jid, row=None):
        """Return the bounded trace length without putting the trace back in job JSON."""
        try:
            path = self._trace_path(jid)
            if path is not None and path.is_file():
                with open(path, 'rb') as fh:
                    return min(TRACE_KEEP, sum(1 for raw in fh if raw.strip()))
        except OSError:
            pass
        return min(TRACE_KEEP, len((row or {}).get('install_trace') or []))

    def drop_install_trace(self, jid):
        try:
            path = self._trace_path(jid)
            if path is not None:
                path.unlink(missing_ok=True)
        except OSError:
            pass
