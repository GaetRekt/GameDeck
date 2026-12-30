"""Lightweight progress probe for opaque YAD Simple Installer pipelines.

Some LinuxRuleZ YSI scripts invoke ``pv`` without ``--force``.  When Decky captures
stdout/stderr through a pipe, pv then emits no progress at all.  The installer is
still working, so GameDeck samples the Linux procfs I/O counters of the pipeline
child (prefer pv, then tail, then zstd) instead of scanning the destination tree.
This is read-only, cheap, and does not add disk traversal while a large game is
being extracted.
"""
from __future__ import annotations

from pathlib import Path


_CANDIDATES = {
    # pv commonly uses splice(2): /proc/<pid>/io rchar then stays almost zero.
    # tail is the reliable compressed-payload reader for LinuxRuleZ YSI scripts.
    'tail': 0,
    'pv': 1,
    'zstd': 2,
    'unzstd': 2,
    'zstdcat': 2,
}


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''


def _children(proc_root: Path, pid: int) -> list[int]:
    raw = _read_text(proc_root / str(pid) / 'task' / str(pid) / 'children')
    out = []
    for token in raw.split():
        try:
            out.append(int(token))
        except ValueError:
            pass
    return out


def _ppid_map(proc_root: Path) -> dict[int, list[int]]:
    """Fallback for procfs mounts that hide task/*/children."""
    out: dict[int, list[int]] = {}
    try: entries=list(proc_root.iterdir())
    except OSError: return out
    for item in entries:
        if not item.name.isdigit(): continue
        raw=_read_text(item/'stat')
        end=raw.rfind(')')
        if end < 0: continue
        fields=raw[end+2:].split()
        if len(fields) < 2: continue
        try: ppid=int(fields[1]); pid=int(item.name)
        except ValueError: continue
        out.setdefault(ppid,[]).append(pid)
    return out


def _descendants(proc_root: Path, root_pid: int, limit: int = 96) -> list[int]:
    root=int(root_pid); direct=_children(proc_root,root); mapping=None
    if not direct: mapping=_ppid_map(proc_root)
    out, todo, seen = [], [root], {root}
    while todo and len(out) < limit:
        parent=todo.pop(0)
        children=_children(proc_root,parent) if mapping is None else mapping.get(parent,[])
        for child in children:
            if child <= 0 or child in seen: continue
            seen.add(child); out.append(child); todo.append(child)
            if len(out) >= limit: break
    return out


def _proc_name(proc_root: Path, pid: int) -> str:
    try:
        raw = (proc_root / str(pid) / 'cmdline').read_bytes().split(b'\0', 1)[0]
        if raw:
            return Path(raw.decode('utf-8', 'replace')).name.lower()
    except OSError:
        pass
    return _read_text(proc_root / str(pid) / 'comm').strip().lower()


def _rchar(proc_root: Path, pid: int) -> int:
    for line in _read_text(proc_root / str(pid) / 'io').splitlines():
        if line.startswith('rchar:'):
            try:
                return max(0, int(line.split(':', 1)[1].strip()))
            except ValueError:
                return 0
    return 0


class YsiScriptProgressProbe:
    """Estimate compressed-payload progress from child-process read counters."""

    def __init__(self, root_pid: int, archive_size: int, proc_root: str | Path = '/proc'):
        self.root_pid = int(root_pid or 0)
        self.archive_size = max(0, int(archive_size or 0))
        self.proc_root = Path(proc_root)
        self._last_pct = 0.0
        self._source = ''
        self._pid = 0
        self._samples = 0

    @property
    def known(self) -> bool:
        return bool(self._pid)

    def sample(self) -> dict | None:
        if self.root_pid <= 0 or self.archive_size <= 0:
            return None
        # Once the reader process is known, read only its io counter (one file)
        # instead of re-walking the process tree; fall back to a walk if it exited.
        # And re-walk every tenth sample — Raft (LinuxRuleZ) stayed at 0.0008 % while zstd had unpacked
        # 5.2 GB: the first reader found read a few bytes and was kept.
        self._samples += 1
        if self._pid and self._samples % 10:
            read = _rchar(self.proc_root, self._pid)
            if read > 0:
                pct = min(99.5, max(self._last_pct, read * 100.0 / self.archive_size))
                self._last_pct = pct
                return {'progress': pct, 'source': self._source, 'pid': self._pid, 'read_bytes': read}
            self._pid = 0
        ranked = []
        for pid in _descendants(self.proc_root, self.root_pid):
            name = _proc_name(self.proc_root, pid)
            if name not in _CANDIDATES:
                continue
            read = _rchar(self.proc_root, pid)
            if read <= 0:
                continue
            ranked.append((_CANDIDATES[name], -read, pid, name, read))
        if not ranked:
            return None
        # The preferred names, among readers that really read — not a reader of a few bytes beside the one
        # that carries the payload (Raft: 0.0008 % while zstd had unpacked 5.2 GB).
        most = max(row[4] for row in ranked)
        ranked = sorted(row for row in ranked if row[4] * 100 >= most)
        _rank, _neg, pid, name, read = ranked[0]
        # rchar may include a tiny amount of process/startup traffic.  Clamp before
        # completion so the real process exit remains the authority for 100 %.
        pct = min(99.5, max(self._last_pct, read * 100.0 / self.archive_size))
        self._last_pct = pct
        self._source = f'procfs-{name}'
        self._pid = pid
        return {'progress': pct, 'source': self._source, 'pid': pid, 'read_bytes': read}


__all__ = ['YsiScriptProgressProbe']
