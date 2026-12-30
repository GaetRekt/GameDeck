"""Identify only the reviewed check below this live installer, UID and prefix."""
import os
from pathlib import Path


def process_row(pid):
    try:
        p = Path('/proc') / str(pid)
        raw = (p / 'stat').read_text();fields = raw.rpartition(')')[2].split()
        return {'pid':int(pid), 'parent':int(fields[1]), 'stamp':fields[19],
                'uid':p.stat().st_uid, 'name':(p / 'comm').read_text().strip().casefold()}
    except (OSError, ValueError, IndexError):return None


def owned_verifiers(proc, uid, prefix):
    if proc.poll() is not None:return []
    rows = {int(p.name):row for p in Path('/proc').iterdir() if p.name.isdigit() and (row:=process_row(int(p.name)))}
    ids = {proc.pid}
    for _ in range(24):
        expanded = ids | {pid for pid,row in rows.items() if row['parent'] in ids}
        if expanded == ids:break
        ids = expanded
    result = []
    for pid in ids:
        row = rows.get(pid)
        if not row or row['uid'] != uid or row['name'] != 'quicksfv.exe':continue
        try:
            env = dict(x.split(b'=',1) for x in (Path('/proc')/str(pid)/'environ').read_bytes().split(b'\0') if b'=' in x)
            if os.path.normpath(os.fsdecode(env.get(b'WINEPREFIX',b''))) == os.path.normpath(str(prefix)):result.append(row)
        except OSError:pass
    return result
