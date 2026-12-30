from collections import deque
from datetime import datetime
import json
import os
import threading
import time
from pathlib import Path
from .redaction import redact_text


class LogBuffer:
    """Redacted in-memory journal, optionally mirrored to a small rotating file.

    The file keeps the history across plugin reloads/console reboots so a diagnostic
    taken after a freeze or a failed install still contains what happened before it.
    Two generations of ``max_bytes`` each; failures to write never affect callers.
    """
    # per-item diagnostics ([metadata:bind], [metadata:search]…) are written for every
    # game of a scan: 15k games rotated the 2 × 512 KiB file ~12 times and pushed every
    # earlier warning out of the journal. Info lines with these tags are capped per tag and
    # window, then summarised once; warnings/errors are never capped.
    VERBOSE_PREFIX = '[metadata:'
    VERBOSE_WINDOW_S = 600.0
    VERBOSE_PER_WINDOW = 40

    def __init__(self, maxlen=300, path=None, max_bytes=512 * 1024):
        self.rows = deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._verbose = {}
        self.path = Path(path) if path else None
        self.max_bytes = int(max_bytes)
        if self.path:
            self._load_tail()

    def _load_tail(self):
        try:
            with open(self.path, 'rb') as fh:
                fh.seek(max(0, self.path.stat().st_size - 256 * 1024))
                lines = fh.read().decode('utf-8', 'replace').splitlines()
        except OSError:
            return
        for line in lines[-self.rows.maxlen:]:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and 'message' in row:
                self.rows.append({'time': str(row.get('time', '')), 'level': str(row.get('level', '')), 'message': str(row.get('message', ''))})

    def _persist(self, row):
        if not self.path:
            return
        try:
            from .atomic_io import take_folder_owner
            if not self.path.parent.is_dir():
                self.path.parent.mkdir(parents=True, exist_ok=True)
                take_folder_owner(self.path.parent)   # A folder created by root takes the owner of the folder it is in
            if self.path.exists() and self.path.stat().st_size > self.max_bytes:
                os.replace(self.path, self.path.with_name(self.path.name + '.1'))
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, 'O_NOFOLLOW', 0), 0o600)
            take_folder_owner(self.path, fd)   # root's journal in the Decky user's folder stayed root:root
            with os.fdopen(fd, 'a', encoding='utf-8', errors='backslashreplace') as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + '\n')
        except OSError:
            pass

    def _verbose_gate(self, text):
        """Under the lock: (allowed, summary) for a capped info line."""
        end = text.find(']', 0, 48)
        tag = text[:end + 1] if end > 0 else text[:32]
        now = time.monotonic()
        state = self._verbose.get(tag)
        summary = ''
        if state is None or now - state[0] >= self.VERBOSE_WINDOW_S:
            if state and state[2]:
                summary = f'{tag} {state[2]} ligne(s) similaire(s) non journalisée(s) (détail : export diagnostic)'
            state = self._verbose[tag] = [now, 0, 0]
        if state[1] >= self.VERBOSE_PER_WINDOW:
            state[2] += 1
            return False, summary
        state[1] += 1
        return True, summary

    def flush_verbose(self):
        """Write the pending "N similar lines" summaries now (end of a scan)."""
        stamp = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            for tag, state in list(self._verbose.items()):
                if state[2]:
                    row = {"time": stamp, "level": "info", "message": f'{tag} {state[2]} ligne(s) similaire(s) non journalisée(s) (détail : export diagnostic)'}
                    self.rows.append(row)
                    self._persist(row)
            self._verbose.clear()

    def add(self, level, message):
        text = redact_text(message)
        stamp = datetime.now().isoformat(timespec="seconds")
        with self._lock:
            if level == 'info' and text.startswith(self.VERBOSE_PREFIX):
                allowed, summary = self._verbose_gate(text)
                if summary:
                    row = {"time": stamp, "level": "info", "message": summary}
                    self.rows.append(row)
                    self._persist(row)
                if not allowed:
                    return
            row = {"time": stamp, "level": level, "message": text}
            self.rows.append(row)
            self._persist(row)

    def list(self):
        with self._lock:
            return list(self.rows)

    def important(self, limit=240):
        """Persistent support events that survive metadata/info log spam."""
        rows=[]; paths=[]
        if self.path:paths=[self.path.with_name(self.path.name+'.1'),self.path]
        for path in paths:
            try:lines=path.read_text(encoding='utf-8',errors='replace').splitlines()
            except OSError:continue
            for line in lines:
                try:row=json.loads(line)
                except ValueError:continue
                level=str(row.get('level') or '').lower();msg=str(row.get('message') or '')
                if level in {'error','warning','critical'} or any(x in msg.lower() for x in ('auto update','resolver','install','crash','catalog sync','source refresh','rate-limit','rate limit')):rows.append(row)
        return rows[-max(1,min(int(limit or 240),500)):]
