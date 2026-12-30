"""Bounded local target inspection for explicit, reviewed launch modes."""
import hashlib
import os
import stat
from pathlib import Path, PurePosixPath


class ModeTargetError(ValueError):
    pass


def relative_target(value):
    if not isinstance(value, str) or not value or len(value) > 240 or '\\' in value or any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise ModeTargetError('invalid_target')
    p = PurePosixPath(value)
    if p.is_absolute() or ':' in value or any(x in ('', '.', '..') for x in value.split('/')) or len(p.parts) > 8:
        raise ModeTargetError('invalid_target')
    if any(x.casefold() in {'_original', '_crack', '_commonredist', 'redist', '__macosx'} for x in p.parts):
        raise ModeTargetError('auxiliary_target')
    if p.name.casefold().startswith(('setup', 'unins', 'vcredist', 'dxsetup')):
        raise ModeTargetError('installer_target')
    return p


def _identity(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def inspect_target(root, relative, runner):
    """No directory scan, target symlink traversal, FIFO wait or full executable read."""
    path = relative_target(relative)
    root = Path(root)
    if not root.is_absolute() or root == Path('/'):
        raise ModeTargetError('invalid_root')
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    directory = target = None
    try:
        directory = os.open(root, flags | os.O_DIRECTORY)
        base = os.fstat(directory)
        for part in path.parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
            os.close(directory)
            directory = child
        target = os.open(path.name, flags | os.O_NONBLOCK, dir_fd=directory)
        before = os.fstat(target)
        if not stat.S_ISREG(before.st_mode) or before.st_size < 4:
            raise ModeTargetError('not_executable_file')
        header = os.pread(target, 256, 0)
        if runner in {'wine', 'proton', 'umu'}:
            offset = int.from_bytes(header[60:64], 'little') if len(header) >= 64 else 0
            if header[:2] != b'MZ' or not 64 <= offset <= 1024 * 1024 or offset + 4 > before.st_size or os.pread(target, 4, offset) != b'PE\0\0':
                raise ModeTargetError('not_windows_executable')
        elif runner == 'native':
            if not before.st_mode & 0o111 or not (header.startswith(b'\x7fELF') or header.startswith(b'#!')):
                raise ModeTargetError('not_native_executable')
        else:
            raise ModeTargetError('invalid_runner')
        after = os.fstat(target)
        if _identity(before) != _identity(after):
            raise ModeTargetError('target_changed')
        return {'root': [base.st_dev, base.st_ino], 'file': _identity(after), 'header_sha256': hashlib.sha256(header).hexdigest()}
    except OSError as exc:
        raise ModeTargetError('target_unavailable') from exc
    finally:
        if target is not None:
            os.close(target)
        if directory is not None:
            os.close(directory)
