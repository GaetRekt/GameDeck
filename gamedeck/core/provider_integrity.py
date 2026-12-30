"""Streaming, symlink-safe integrity helpers for executable provider packages."""
import hashlib
import os
import stat
from pathlib import Path
from .i18n import tr


def _open_regular(path, *, max_bytes=None):
    path=Path(path);flags=os.O_RDONLY|getattr(os,'O_CLOEXEC',0)|getattr(os,'O_NOFOLLOW',0)
    fd=os.open(str(path),flags)
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):raise PermissionError(tr(f'Fichier provider non régulier : {path}', f'Provider file is not a regular file: {path}'))
        if max_bytes is not None and st.st_size>int(max_bytes):raise ValueError(tr(f'Fichier provider trop volumineux : {path}', f'Provider file too large: {path}'))
        return fd,int(st.st_size)
    except Exception:
        os.close(fd);raise


def file_sha256(path, *, max_bytes=None):
    fd,size=_open_regular(path,max_bytes=max_bytes);h=hashlib.sha256();total=0
    with os.fdopen(fd,'rb') as fh:
        for chunk in iter(lambda:fh.read(1024*1024),b''):
            total+=len(chunk)
            if max_bytes is not None and total>int(max_bytes):raise ValueError(tr(f'Fichier provider trop volumineux : {path}', f'Provider file too large: {path}'))
            h.update(chunk)
    return h.hexdigest(),size


def tree_sha256(root):
    """Historical tree digest, streamed without loading package files into memory."""
    root=Path(root).resolve();h=hashlib.sha256();rows=[]
    for p in root.rglob('*'):
        if not p.is_file() or p.is_symlink():continue
        rel=p.relative_to(root)
        if '__pycache__' in rel.parts or p.suffix=='.pyc':continue
        rows.append((rel.as_posix(),p))
    for rel,p in sorted(rows,key=lambda x:x[0]):
        fd,size=_open_regular(p)
        h.update(rel.encode('utf-8'));h.update(b'\0');h.update(str(size).encode('ascii'));h.update(b'\0')
        with os.fdopen(fd,'rb') as fh:
            for chunk in iter(lambda:fh.read(1024*1024),b''):h.update(chunk)
        h.update(b'\0')
    return h.hexdigest()
