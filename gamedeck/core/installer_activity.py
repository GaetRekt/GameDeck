"""Bounded numeric activity of one owned installer tree; never estimated progress."""
import os
import time
from pathlib import Path

MAX_PROCESSES = 128


class InstallerActivity:
    def __init__(self, pid, proc_root=Path('/proc'), clock=time.monotonic):
        self.pid = int(pid)
        self.root = Path(proc_root)
        self.clock = clock
        self.ticks = os.sysconf('SC_CLK_TCK')
        self.identity = self._read(self.pid)
        self.previous = {}
        self.at = None

    def _read(self, pid):
        try:
            path = self.root / str(pid)
            fields = path.joinpath('stat').read_text().rpartition(')')[2].split()
            io = dict(line.split(':', 1) for line in path.joinpath('io').read_text().splitlines())
            return (int(fields[19]), int(fields[11]) + int(fields[12]),
                    int(io['read_bytes']), int(io['write_bytes']), int(fields[1]),
                    int(io.get('rchar', 0)), int(io.get('wchar', 0)))
        except (OSError, ValueError, KeyError, IndexError):
            return None

    def sample(self):
        now = self.clock()
        current_root = self._read(self.pid)
        if not self.identity or not current_root or current_root[0] != self.identity[0]:
            self.previous = {}
            return {'available': False}
        current, pending, seen, truncated = {}, [(self.pid, None)], set(), False
        while pending and len(seen) < MAX_PROCESSES:
            pid, parent = pending.pop()
            if pid in seen:
                continue
            seen.add(pid)
            row = self._read(pid)
            if not row or (parent is not None and row[4] != parent):
                truncated = True
                continue
            current[pid] = row
            try:
                with (self.root / str(pid) / 'task' / str(pid) / 'children').open() as handle:
                    children = handle.read(4096)
                truncated |= len(children) == 4096
                values = children.split(maxsplit=MAX_PROCESSES)
                truncated |= len(values) > MAX_PROCESSES
                for value in values[:MAX_PROCESSES]:
                    if value.isdigit() and int(value) not in seen:
                        if len(pending) < MAX_PROCESSES:
                            pending.append((int(value), pid))
                        else:
                            truncated = True
            except OSError:
                truncated = True
        truncated |= bool(pending)
        # Recheck the root: an exit/PID reuse must not attribute another tree's IO.
        check = self._read(self.pid)
        if not check or check[0] != self.identity[0]:
            self.previous = {}
            return {'available': False}
        interval = now - self.at if self.at is not None else 0
        delta = [0, 0, 0, 0, 0]
        for pid, row in current.items():
            old = self.previous.get(pid)
            if old and old[0] == row[0]:
                for index, field in enumerate((1, 2, 3, 5, 6)):
                    delta[index] += max(0, row[field] - old[field])
        self.previous, self.at = current, now
        return {'available': interval > 0, 'interval_ms': round(max(0, interval) * 1000),
                'cpu_percent': round(delta[0] / self.ticks / interval * 100, 1) if interval > 0 else 0,
                'read_bytes': delta[1], 'write_bytes': delta[2],
                'read_chars': delta[3], 'write_chars': delta[4],
                'processes': len(current), 'truncated': truncated}
