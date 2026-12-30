"""Symlink-safe user-facing file primitives for the privileged Decky backend."""
from __future__ import annotations

import os
import shutil
import stat
from pathlib import Path;from .i18n import tr

def _open_parent(path: Path):
    flags=os.O_RDONLY|os.O_DIRECTORY|getattr(os,'O_CLOEXEC',0)|getattr(os,'O_NOFOLLOW',0)
    try:return os.open(str(path.parent),flags)
    except OSError as exc:
        if exc.errno in {__import__('errno').ELOOP,__import__('errno').ENOTDIR}:raise PermissionError(tr(f'Dossier parent non sûr (lien symbolique refusé) : {path.parent}', f'Unsafe parent folder (symbolic link refused): {path.parent}')) from exc
        raise

def _require_user_parent(dfd, path: Path, ctx):
    if ctx is not None and ctx.privileged and os.fstat(dfd).st_uid != ctx.uid:
        raise PermissionError(tr(f'Dossier non détenu par l’utilisateur Decky : {path.parent}', f'Folder not owned by the Decky user: {path.parent}'))

def safe_atomic_write(path, payload: bytes, mode=0o644, *, ctx=None):
    """Atomic, O_NOFOLLOW write inside an already user-owned directory."""
    import secrets as _secrets
    p = Path(path); dfd = _open_parent(p); tmp = None
    try:
        _require_user_parent(dfd, p, ctx)
        for _ in range(16):
            tmp = f'.{p.name}.{_secrets.token_hex(8)}.tmp'
            try:
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=dfd)
                break
            except FileExistsError:
                tmp = None
        else:
            raise FileExistsError(tr('Impossible de créer un fichier temporaire sûr', 'Cannot create a safe temporary file'))
        try:
            with os.fdopen(fd, 'wb') as fh:
                fh.write(payload); fh.flush(); os.fsync(fh.fileno()); os.fchmod(fh.fileno(), mode)
                if ctx is not None and ctx.privileged: os.fchown(fh.fileno(), ctx.uid, ctx.gid)
            os.replace(tmp, p.name, src_dir_fd=dfd, dst_dir_fd=dfd); tmp = None
        finally:
            if tmp is not None:
                try: os.unlink(tmp, dir_fd=dfd)
                except OSError: pass
    finally:
        os.close(dfd)

def safe_copy_file(source, path, mode=0o600, *, ctx=None):
    """Stream a verified file into a symlink-safe atomic destination."""
    import secrets as _secrets
    p = Path(path); src = Path(source); dfd = _open_parent(p); tmp = None
    try:
        _require_user_parent(dfd, p, ctx)
        for _ in range(16):
            tmp = f'.{p.name}.{_secrets.token_hex(8)}.tmp'
            try:
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=dfd); break
            except FileExistsError: tmp = None
        else: raise FileExistsError(tr('Impossible de créer un fichier temporaire sûr', 'Cannot create a safe temporary file'))
        try:
            src_flags = os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NOFOLLOW', 0); src_fd = None
            try:
                src_fd = os.open(str(src), src_flags); src_st = os.fstat(src_fd)
                if not stat.S_ISREG(src_st.st_mode):
                    raise PermissionError(tr(f'Fichier source non régulier refusé : {src}', f'Non-regular source file refused: {src}'))
                with os.fdopen(src_fd, 'rb') as inp, os.fdopen(fd, 'wb') as out:
                    src_fd = fd = None
                    shutil.copyfileobj(inp, out, 1024 * 1024); out.flush(); os.fsync(out.fileno()); os.fchmod(out.fileno(), mode)
                    if ctx is not None and ctx.privileged: os.fchown(out.fileno(), ctx.uid, ctx.gid)
            finally:
                for leftover in (x for x in (src_fd, fd) if x is not None): os.close(leftover)
            os.replace(tmp, p.name, src_dir_fd=dfd, dst_dir_fd=dfd); tmp = None
        finally:
            if tmp is not None:
                try: os.unlink(tmp, dir_fd=dfd)
                except OSError: pass
    finally: os.close(dfd)

def safe_open_read_binary(path, *, ctx=None, max_bytes=None):
    """Open an already-existing regular user file without following its final symlink."""
    p=Path(path);fd=os.open(str(p),os.O_RDONLY|getattr(os,'O_CLOEXEC',0)|getattr(os,'O_NOFOLLOW',0))
    try:
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):raise PermissionError(tr(f'Fichier non régulier refusé : {p}', f'Non-regular file refused: {p}'))
        if ctx is not None and ctx.privileged and st.st_uid!=ctx.uid:raise PermissionError(tr(f'Fichier non détenu par l’utilisateur Decky : {p}', f'File not owned by the Decky user: {p}'))
        if max_bytes is not None and st.st_size>int(max_bytes):raise ValueError(tr(f'Fichier trop volumineux : {p}', f'File too large: {p}'))
        out=os.fdopen(fd,'rb');fd=None;return out
    finally:
        if fd is not None:os.close(fd)

def safe_read_bytes(path, *, ctx=None, max_bytes=None):
    with safe_open_read_binary(path,ctx=ctx,max_bytes=max_bytes) as fh:data=fh.read(None if max_bytes is None else int(max_bytes)+1)
    if max_bytes is not None and len(data)>int(max_bytes):raise ValueError(tr(f'Fichier trop volumineux : {path}', f'File too large: {path}'))
    return data

def safe_read_text(path, *, ctx=None, max_bytes=None, encoding='utf-8', errors='strict'):
    return safe_read_bytes(path,ctx=ctx,max_bytes=max_bytes).decode(encoding,errors)

def safe_open_binary(path, *, append=False, mode=0o600, ctx=None):
    """Open/create a regular user file without following a final-component symlink."""
    p = Path(path); dfd = _open_parent(p); fd = None
    try:
        _require_user_parent(dfd, p, ctx); existed = False
        try:
            before = os.stat(p.name, dir_fd=dfd, follow_symlinks=False); existed = True
            if not stat.S_ISREG(before.st_mode): raise PermissionError(tr(f'Fichier non régulier refusé : {p}', f'Non-regular file refused: {p}'))
            if ctx is not None and ctx.privileged and before.st_uid != ctx.uid:
                raise PermissionError(tr(f'Fichier non détenu par l’utilisateur Decky : {p}', f'File not owned by the Decky user: {p}'))
        except FileNotFoundError: pass
        # O_EXCL if absent, truncate after the user check: a hard link swapped in is never truncated/chowned.
        flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | (os.O_APPEND if append else 0) | (0 if existed else os.O_EXCL)
        fd = os.open(p.name, flags, mode, dir_fd=dfd); current = os.fstat(fd)
        if not stat.S_ISREG(current.st_mode): raise PermissionError(tr(f'Fichier non régulier refusé : {p}', f'Non-regular file refused: {p}'))
        if ctx is not None and ctx.privileged:
            if existed and current.st_uid != ctx.uid: raise PermissionError(tr(f'Fichier non détenu par l’utilisateur Decky : {p}', f'File not owned by the Decky user: {p}'))
            os.fchown(fd, ctx.uid, ctx.gid)
        if not append: os.ftruncate(fd, 0)
        os.fchmod(fd, mode); out = os.fdopen(fd, 'ab' if append else 'wb', buffering=0); fd = None; return out
    finally:
        if fd is not None: os.close(fd)
        os.close(dfd)
