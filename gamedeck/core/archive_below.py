"""A Linux « .run » that is a shell script followed by its game in a
tar archive, after a line ``__ARCHIVE_BELOW__`` (Xash3D FWGS's packages, and the like). It was taken for the game's program:
« Install complete » with the script itself as the executable. It is an archive: its tar is unfolded in Python (no shell, no
script of the package run — never its ``install_deps.sh``, which installs system packages), and the folder is analysed as
any archive's.

Bounded: the marker is looked for in the first 256 KB, the tar is read as a stream (gz, bz2 or xz), every member is checked
(no absolute path, no « .. », no device, no link leaving the folder) and the whole is capped as the 7-Zip archives are."""
from __future__ import annotations

import os
import re
import tarfile
from pathlib import Path

MARKER = b'__ARCHIVE_BELOW__'
HEADER = 256 * 1024
MOST_ENTRIES = 250_000
MOST_BYTES = 512 * 1024 ** 3
_LINE = re.compile(rb'(?m)^__ARCHIVE_BELOW__\r?\n')


def payload_offset(path) -> int | None:
    """Where the tar begins in a script followed by its archive, None when the file is no such script."""
    p = Path(path)
    try:
        if p.is_symlink() or not p.is_file():
            return None
        with p.open('rb') as f:
            head = f.read(HEADER)
    except OSError:
        return None
    if not head.startswith(b'#!'):
        return None
    m = None
    for m in _LINE.finditer(head):
        pass   # the last marker line: the script names it once in a test (`sed … __ARCHIVE_BELOW__`) before the real one
    if m is None:
        return None
    try:
        if m.end() >= p.stat().st_size:
            return None
    except OSError:
        return None
    return m.end()


def _safe(member: tarfile.TarInfo, root: Path) -> bool:
    name = member.name.replace('\\', '/')
    if not name or name.startswith('/') or '..' in Path(name).parts:
        return False
    if member.isdev() or member.isfifo():
        return False
    if member.issym() or member.islnk():
        target = member.linkname.replace('\\', '/')
        if target.startswith('/'):
            return False
        base = (root / name).parent if member.issym() else root
        resolved = os.path.normpath(str(base / target))
        if not (resolved == str(root) or resolved.startswith(str(root) + os.sep)):
            return False
    return True


def unfold(path, destination, cancelled=lambda: False) -> int:
    """The archive of ``path`` unfolded into ``destination``; how many members were written. Raises on a refused member."""
    start = payload_offset(path)
    if start is None:
        raise ValueError('no archive below this script')
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=True)
    root = root.resolve()
    written, total = 0, 0
    with open(path, 'rb') as f:
        f.seek(start)
        with tarfile.open(fileobj=f, mode='r|*') as tar:
            for member in tar:
                if cancelled():
                    raise RuntimeError('cancelled')
                if not _safe(member, root):
                    raise RuntimeError(f'refused member: {member.name[:200]}')
                written += 1
                total += max(0, int(member.size or 0))
                if written > MOST_ENTRIES or total > MOST_BYTES:
                    raise RuntimeError('archive too large')
                member.mode = (member.mode or 0o644) & 0o755
                member.uid = member.gid = 0
                member.uname = member.gname = ''
                if hasattr(tarfile, 'data_filter'):
                    tar.extract(member, root, filter='data')
                else:   # pragma: no cover — every Python of Decky has the filter since 3.11.4
                    tar.extract(member, root)
    return written


def unfolded(path, destination, cancelled=lambda: False) -> bool:
    """The archive below a script unfolded into ``destination`` (True), or False when ``path`` is no such script."""
    if payload_offset(path) is None:
        return False
    unfold(path, destination, cancelled)
    return True


_SYSTEM_PACKAGES = re.compile(rb'(?m)^[^#\n]*\b(?:sudo|pkexec|apt-get|apt|pacman|dnf|yum|zypper|emerge|xbps-install|apk)\s+(?:-\S+\s+)*(?:install|-S\w*|add|update|upgrade)\b')


def system_packages(path) -> bool:
    """A script whose name says it installs dependencies, or whose lines call a system package manager (« install_deps.sh »
    of): never run, never the game."""
    stem = Path(path).stem.lower().replace('-', '_')
    if re.search(r'(?:^|_)(?:install|get|setup)_?(?:deps|dependencies|requirements|prereqs?)(?:_|$)', stem):
        return True
    try:
        with open(path, 'rb') as f:
            head = f.read(64 * 1024)
    except OSError:
        return False
    return head.startswith(b'#!') and bool(_SYSTEM_PACKAGES.search(head))
