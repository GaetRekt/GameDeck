"""Atomic primitives for GameDeck-owned internal state.

Unlike ``user_context.safe_*`` these helpers intentionally do not impose Decky-user
ownership: plugin settings/runtime directories may be root-owned when the Decky plugin
runs with the ``root`` flag.

The final parent directory is opened as a directory file descriptor and, where the
platform supports it, with ``O_NOFOLLOW``.  Temporary files are created by name inside
that already-open directory and the final replace is also relative to that fd.  This
prevents a last-component symlink swap from redirecting a root backend write outside
GameDeck's internal state directory while preserving atomic replace semantics.

The root backend left its files (torrent-jobs.json, downloads.json, catalog-jobs.json,
identity-platforms.json, runtime-health.json…) as root:root in the settings folder Decky gives to the Decky user at each
load — a file of that folder then belonged to root until the next load. A file written by root now takes the owner of the
folder it is written in (``_folder_owner``): root's in a root folder, the Decky user's in his. A copy keeps the mode of its
original when that is narrower (a backup of a 0600 file is never 0644).
"""
from __future__ import annotations
import errno
import json
import os
import secrets
import shutil
import time
from pathlib import Path
from .i18n import tr


def _open_parent(path: Path) -> int:
    """Open the destination parent as a directory without following its final symlink."""
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        return os.open(str(path), flags)
    except OSError as exc:
        if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
            raise OSError(tr(f"Répertoire interne du Catalogue non sûr (lien symbolique refusé) : {path}", f'Unsafe Catalog internal folder (symbolic link refused): {path}')) from exc
        raise


def _temp_name(name: str) -> str:
    return f".{name}.{secrets.token_hex(12)}.tmp"


def _open_temp(dfd: int, name: str, mode: int) -> tuple[int, str]:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_CLOEXEC"):
        flags |= os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    # A collision is extremely unlikely, but retry rather than making atomic writes
    # spuriously fail if a stale/random temp name already exists.
    for _ in range(8):
        tmp_name = _temp_name(name)
        try:
            return os.open(tmp_name, flags, int(mode), dir_fd=dfd), tmp_name
        except FileExistsError:
            continue
    raise FileExistsError(tr(f"Impossible de créer un temporaire atomique pour {name}", f'Cannot create an atomic temporary file for {name}'))


def _folder_owner(fd: int, dfd: int) -> None:
    """When root writes, the file takes the owner of its folder (a folder of the Decky user: his; root's: root's)."""
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return
    try:
        st = os.fstat(dfd)
        if st.st_uid != 0 or st.st_gid != 0:
            os.fchown(fd, st.st_uid, st.st_gid)
    except OSError:
        pass   # a filesystem without owners: the file stays as written


def take_folder_owner(path, fd=None) -> None:
    """The same rule for a file root writes without these helpers — the catalogue's
    SQLite index and the Store's filter table, the journal, the install traces, a download — it takes the owner of the
    folder it is in (the Decky user's settings folder: his). ``fd``: the file is open (chowned through it). A link is
    never followed; a folder of root, or a backend that is not root: nothing changes."""
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        return
    try:
        target = Path(path)
        st = os.stat(target.parent)
        if st.st_uid == 0 and st.st_gid == 0:
            return
        if fd is not None:
            os.fchown(fd, st.st_uid, st.st_gid)
        else:
            os.chown(target, st.st_uid, st.st_gid, follow_symlinks=False)
    except (OSError, ValueError, TypeError):
        pass   # a filesystem without owners: the file stays as written


def _sync_dir_fd(dfd: int) -> None:
    try:
        os.fsync(dfd)
    except OSError:
        # Some filesystems do not support fsync on a directory. The file itself is
        # still fsync'd before replace; do not make persistence impossible there.
        pass




def _decode_yielding(raw, encoding, errors, slice_bytes=1 << 20):
    """Decode like ``bytes.decode`` but never in one multi-MiB GIL-holding call."""
    if len(raw) <= 4 * slice_bytes:
        return raw.decode(encoding, errors)
    import codecs
    import time
    decoder = codecs.getincrementaldecoder(encoding)(errors)
    view = memoryview(raw)
    parts = []
    for start in range(0, len(raw), slice_bytes):
        parts.append(decoder.decode(view[start:start + slice_bytes]))
        time.sleep(0)
    parts.append(decoder.decode(b"", final=True))
    return "".join(parts)


class FileTooLarge(OSError):
    """An internal file exceeds its size bound.  Not corruption: never quarantine it."""


def atomic_open_read(path, *, max_bytes=None):
    """Open one GameDeck-owned internal file for binary reading, without following its
    final symlink, after checking it is a regular file within ``max_bytes``.

    The caller owns (and must close) the returned file object.  Lets large
    internal JSON (catalog.json reaches several hundred MiB) be parsed as a stream
    instead of being decoded into one giant string first.
    """
    p = Path(path)
    dfd = _open_parent(p.parent)
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(p.name, flags, dir_fd=dfd)
        try:
            st = os.fstat(fd)
            import stat as _stat
            if not _stat.S_ISREG(st.st_mode):
                raise OSError(tr(f"Fichier interne du Catalogue non régulier : {p}", f'Catalog internal file is not a regular file: {p}'))
            if max_bytes is not None and st.st_size > int(max_bytes):
                raise FileTooLarge(f"Fichier interne GameDeck trop volumineux : {p} ({st.st_size} octets > {int(max_bytes)})")
            fh = os.fdopen(fd, "rb", closefd=True)
            fd = -1
            return fh
        finally:
            if fd >= 0:
                os.close(fd)
    finally:
        os.close(dfd)


def atomic_read_text(path, *, encoding="utf-8", errors="strict", max_bytes=None):
    """Read one GameDeck-owned internal file without following its final symlink.

    Internal state is often read by a root Decky backend.  Writes already use a
    no-follow directory fd; reads must not be the weaker half of that contract.
    """
    p = Path(path)
    # Read bytes, bound them, then decode once.  The text-mode read used to
    # be followed by ``data.encode()`` of the whole result only to measure it —
    # a second full copy and ~50 ms of GIL per 64 MiB catalogue read.
    with atomic_open_read(p, max_bytes=max_bytes) as fh:
        raw = fh.read(None if max_bytes is None else int(max_bytes) + 1)
    if max_bytes is not None and len(raw) > int(max_bytes):
        raise FileTooLarge(f"Fichier interne GameDeck trop volumineux : {p}")
    data = _decode_yielding(raw, encoding, errors)
    del raw
    # Same universal-newline translation as the historical text-mode read.
    if "\r" in data:
        data = data.replace("\r\n", "\n").replace("\r", "\n")
    return data

def atomic_write_bytes(path, data, mode=0o600):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    dfd = _open_parent(p.parent)
    tmp_name = None
    try:
        fd, tmp_name = _open_temp(dfd, p.name, int(mode))
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(bytes(data))
                fh.flush()
                os.fsync(fh.fileno())
                os.fchmod(fh.fileno(), int(mode))
                _folder_owner(fh.fileno(), dfd)
        except BaseException:
            # fdopen owns fd after creation; cleanup is handled by the outer block.
            raise
        os.replace(tmp_name, p.name, src_dir_fd=dfd, dst_dir_fd=dfd)
        tmp_name = None
        _sync_dir_fd(dfd)
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name, dir_fd=dfd)
            except OSError:
                pass
        os.close(dfd)


def atomic_write_text(path, text, mode=0o600):
    # A name read from a disk in an older encoding reaches Python with lone surrogates; one such folder made every
    # save of the file that named it fail, and the whole source disappear. Written as a ``\udcXX``
    # escape: valid UTF-8 on disk, and JSON reads it back as the very same text.
    atomic_write_bytes(path, str(text).encode("utf-8", "backslashreplace"), mode)


def json_chunks(data, *, ensure_ascii=True, separators=(", ", ": "), depth=2):
    """Byte-identical to ``JSONEncoder(...).iterencode(data)`` but ~4x faster.

    ``iterencode`` always runs CPython's pure-Python encoder (the C accelerator
    is only used by one-shot ``dumps``). The two outer container levels are walked here
    and every element below is encoded by one C ``json.dumps`` call: each call holds the
    GIL for about a millisecond on a game row, so the guarantee (no single
    150 ms encode starving Decky's event loop) is kept while a 90 MiB catalogue is
    written in 0.8 s instead of 3.1 s."""
    def dump(value):
        return json.dumps(value, ensure_ascii=ensure_ascii, separators=separators)

    return _json_walk(data, 0, depth, separators[0], separators[1], dump)


def _json_walk(value, level, depth, item_sep, key_sep, dump):
    """`json_chunks`' walk — at module level: nested in it and naming itself, it was a reference cycle left by each
    call, which only a full collection frees."""
    # Non-string keys (rare) keep json's own int/float/bool/None key conversion.
    if level < depth and isinstance(value, dict) and value and all(isinstance(k, str) for k in value):
        yield "{"
        for index, (key, item) in enumerate(value.items()):
            yield (item_sep if index else "") + dump(key) + key_sep
            yield from _json_walk(item, level + 1, depth, item_sep, key_sep, dump)
        yield "}"
    elif level < depth and isinstance(value, list) and value:
        yield "["
        for index, item in enumerate(value):
            yield (item_sep if index else "") + dump(item)
        yield "]"
    else:
        yield dump(value)


def atomic_write_chunks(path, chunks, mode=0o600):
    """Same guarantees as atomic_write_bytes (no-follow dir fd, exclusive temp file, file
    and directory fsync, atomic replace) for text produced piece by piece.

    JsonStore serialised the whole catalogue with one ``json.dumps`` call. For a
    10-20 MB catalogue that C call holds the GIL for ~150 ms, so Decky's asyncio loop
    (another thread) could not run: the UI froze at every catalogue save. Writing the
    ``JSONEncoder.iterencode`` chunks releases the GIL between pieces, as an earlier version did."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    dfd = _open_parent(p.parent)
    tmp_name = None
    try:
        fd, tmp_name = _open_temp(dfd, p.name, int(mode))
        with os.fdopen(fd, "w", encoding="utf-8", errors="backslashreplace", newline="") as fh:  # see atomic_write_text
            buf = []
            size = 0
            since_yield = 0
            for chunk in chunks:
                buf.append(chunk)
                size += len(chunk)
                if size >= 32768:
                    payload="".join(buf)
                    fh.write(payload)
                    since_yield += len(payload)
                    buf = []
                    size = 0
                    if since_yield >= 262144:
                        # Large JSON stores are written from worker threads. A tiny
                        # cooperative yield prevents sustained file encoding/writes
                        # from starving Decky's asyncio/controller thread under load.
                        time.sleep(0.0005)
                        since_yield = 0
            if buf:
                fh.write("".join(buf))
            fh.flush()
            os.fsync(fh.fileno())
            os.fchmod(fh.fileno(), int(mode))
            _folder_owner(fh.fileno(), dfd)
            saved_stat = os.fstat(fh.fileno())
        os.replace(tmp_name, p.name, src_dir_fd=dfd, dst_dir_fd=dfd)
        tmp_name = None
        _sync_dir_fd(dfd)
        return (saved_stat.st_ino, saved_stat.st_mtime_ns, saved_stat.st_size)
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name, dir_fd=dfd)
            except OSError:
                pass
        os.close(dfd)


def atomic_copy_file(source, path, mode=0o600):
    p = Path(path)
    src = Path(source)
    p.parent.mkdir(parents=True, exist_ok=True)
    dfd = _open_parent(p.parent)
    tmp_name = None
    try:
        fd, tmp_name = _open_temp(dfd, p.name, int(mode))
        try:
            src_flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
            src_fd = os.open(str(src), src_flags)
            try:
                import stat as _stat
                src_st = os.fstat(src_fd)
                if not _stat.S_ISREG(src_st.st_mode):
                    raise OSError(tr(f"Fichier source interne du Catalogue non régulier : {src}", f'Catalog internal source file is not a regular file: {src}'))
                with os.fdopen(src_fd, "rb") as inp, os.fdopen(fd, "wb") as out:
                    src_fd = fd = -1
                    shutil.copyfileobj(inp, out, 1024 * 1024)
                    out.flush()
                    os.fsync(out.fileno())
                    os.fchmod(out.fileno(), int(mode) & _stat.S_IMODE(src_st.st_mode))   # never wider than the original
                    _folder_owner(out.fileno(), dfd)
            finally:
                if src_fd >= 0:
                    os.close(src_fd)
        finally:
            # Source refused/missing before fdopen took ownership: close the temp fd.
            if fd >= 0:
                os.close(fd)
        os.replace(tmp_name, p.name, src_dir_fd=dfd, dst_dir_fd=dfd)
        tmp_name = None
        _sync_dir_fd(dfd)
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name, dir_fd=dfd)
            except OSError:
                pass
        os.close(dfd)
