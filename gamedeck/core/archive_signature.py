"""Bounded archive identification when a host supplies an opaque filename.

Identification is only a candidate hint. The existing listing, path, size and
extraction checks remain authoritative; a signature never validates a payload.
"""
import os
import stat
import tarfile

MAGICS = (
    (b'PK\x03\x04', 'zip'), (b'PK\x05\x06', 'zip'),
    (b'Rar!\x1a\x07\x00', 'rar'), (b'Rar!\x1a\x07\x01\x00', 'rar'),
    (b'7z\xbc\xaf\x27\x1c', '7z'), (b'\x1f\x8b\x08', 'gzip'),
    (b'\xfd7zXZ\x00', 'xz'), (b'\x28\xb5\x2f\xfd', 'zstd'),
)
# A disc image (RuTracker editions are often one ISO). Its first volume descriptor sits at 32 768 bytes; the
# standard identifier follows its type byte: ISO 9660 « CD001 », or a UDF recognition sequence « BEA01 ». 7-Zip reads both.
DISC_AT = 32769
DISC_MAGICS = (b'CD001', b'BEA01')


def archive_format(path):
    """Read at most one TAR block, and five bytes of a disc's first volume descriptor, from a regular, non-symlink file."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return ''
            head = stream.read(512)
            stream.seek(DISC_AT)
            disc = stream.read(5)
    except (OSError, ValueError):
        return ''
    for magic, kind in MAGICS:
        if head.startswith(magic):
            return kind
    if head.startswith(b'BZh') and b'1' <= head[3:4] <= b'9':
        return 'bzip2'
    if disc in DISC_MAGICS:
        return 'iso'
    try:
        tarfile.TarInfo.frombuf(head, 'utf-8', 'surrogateescape')
    except (tarfile.HeaderError, ValueError):
        return ''
    return 'tar'
