"""A compressed tar unpacked in one pass.

``getmembers()`` unpacks the whole stream to list it, then ``extractall`` goes back to the start and unpacks it all a
second time: a 15 GB ``.tar.xz`` cost two full decompressions on one core, the first one with no progress at all.
The members are now taken one at a time as ``extractall`` reaches them, so the archive is read once, forward: each one
is checked as it comes (the same caps as before, the stdlib ``data`` filter for paths, links and devices), and the
progress is the share of the archive already read; the size unpacked, unknown before the end, is given once the last
member is written. The decompression stays the stdlib's bounded readers (LZMAFile, GzipFile, BZ2File): tarfile's own
stream mode (``r|*``) slices its whole decoded buffer at each read, which a file of zeros made quadratic.

The room is checked before the first byte for at least the archive's size, the only size known up front, then on every
member against the room free at the start, reserve kept: the member that would not fit stops the unpacking before it
is written, so the disk is never filled by it. The extraction folder is the job's own work folder, removed by its
caller on any failure; the rest of the archive is then listed without being written, and its whole size is noted for
the wait for room (extract_room): one stop asks for all the room it needs, not for what was reached.
"""
import errno
import tarfile
from pathlib import Path

from .archive_signature import archive_format
from .extract_room import note_room, noted
from .i18n import tr

COMPRESSED = {'gzip': 'r:gz', 'bzip2': 'r:bz2', 'xz': 'r:xz', 'zstd': 'r:zst'}   # the signature names the decoder: no probing reads


def one_pass(archive):
    """Whether ``archive`` is a compressed tar this Python unpacks with its ``data`` filter."""
    return hasattr(tarfile, 'data_filter') and archive_format(archive) in COMPRESSED and (archive_format(archive) != 'zstd' or hasattr(tarfile, 'zstopen'))


class _Reader:
    """The archive file, read forward by the decompressor: the cancel is heard and the share read is told at each read."""
    def __init__(self, raw, size, progress, stopped):
        self.raw, self.size, self.progress, self.stopped, self.shown = raw, max(1, size), progress, stopped, 0.0

    def read(self, *args):
        if self.stopped():
            raise RuntimeError(tr('Extraction annulée', 'Extraction cancelled'))
        data = self.raw.read(*args)
        share = min(99.9, 100.0 * self.raw.tell() / self.size)
        if self.progress and share > self.shown:
            self.shown = share
            self.progress(share)
        return data

    def __getattr__(self, name):
        return getattr(self.raw, name)


def _whole(tf):
    """The size of every file of the archive, the rest of it listed forward; 0 when it cannot be read (cancel, damage)."""
    try:
        return sum(max(0, int(m.size or 0)) for m in tf.getmembers() if m.isfile())
    except Exception:
        return 0


def extract(archive, dest, budget, check, progress=None, reserve=0):
    """Unpack ``archive`` into ``dest`` in one pass. ``budget`` is checked once for the room (archive size), ``check``
    (validate_budget) on every member with the running totals."""
    size = Path(archive).stat().st_size
    stopped = getattr(progress, 'stopped', None)
    stopped = stopped if callable(stopped) else (lambda: False)
    if stopped():
        raise RuntimeError(tr('Extraction annulée', 'Extraction cancelled'))
    budget(0, size, 0, size, dest)
    free = noted(dest)[1]   # measured by the budget, before the first byte
    counts = {'entries': 0, 'total': 0, 'largest': 0}

    def members(tf):
        for member in tf:
            if stopped():   # between two members too: a member already decoded needs no more read of the archive
                raise RuntimeError(tr('Extraction annulée', 'Extraction cancelled'))
            counts['entries'] += 1
            if member.isfile():
                grown = max(0, int(member.size or 0))
                counts['total'] += grown
                counts['largest'] = max(counts['largest'], grown)
            check(counts['entries'], counts['total'], counts['largest'], size)
            if free and counts['total'] + reserve > free:
                raise OSError(errno.ENOSPC, tr('Espace insuffisant pour extraire', 'Not enough space to extract'))
            yield member

    if progress:
        progress(0.0)
    with open(archive, 'rb') as raw, tarfile.open(fileobj=_Reader(raw, size, progress, stopped), mode=COMPRESSED[archive_format(archive)]) as tf:
        try:
            tf.extractall(dest, members=members(tf), filter='data')   # never getmembers() first
        except OSError as error:
            if error.errno == errno.ENOSPC:   # the rest is read, never written: the wait for room asks the whole size, once
                note_room(dest, max(size, counts['total'], _whole(tf)), free, reserve)
            raise
    exact = getattr(progress, 'on_bytes', None)
    if callable(exact) and counts['total']:
        exact(counts['total'], counts['total'])   # the size unpacked, known at the end: the line says it as a zip's
    elif progress:
        progress(100.0)
