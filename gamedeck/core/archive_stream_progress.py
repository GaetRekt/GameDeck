"""Observe actual decoded bytes while retaining stdlib extraction and safety filters."""
from .i18n import tr


class ByteProgress:
    def __init__(self, callback, total):
        self.callback, self.total, self.done = callback, max(0, total), 0
        self.emit()

    def emit(self):
        richer = getattr(self.callback, 'on_bytes', None)
        if richer:
            richer(self.done, self.total)
        else:
            self.callback(100.0 * self.done / self.total if self.total else 0.0)

    def read(self, data):
        self.done = min(self.total, self.done + len(data))
        self.emit()
        return data

    def finish(self):
        self.done = self.total
        if self.total:
            self.emit()
        else:
            self.callback(100.0)


class CountingReader:
    def __init__(self, stream, progress):
        self.stream, self.progress = stream, progress

    def read(self, *args):
        return self.progress.read(self.stream.read(*args))

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return self.stream.__exit__(*args)


def extract_zip(zf, dest, infos, callback):
    progress = ByteProgress(callback, sum(i.file_size for i in infos if not i.is_dir()))
    original = zf.open
    zf.open = lambda *a, **kw: CountingReader(original(*a, **kw), progress)
    try:
        zf.extractall(dest)
        progress.finish()
    finally:
        zf.open = original


def extract_tar(tf, dest, members, callback, **options):
    progress = ByteProgress(callback, sum(m.size for m in members if m.isfile()))
    original = tf.fileobj
    tf.fileobj = CountingReader(original, progress)
    try:
        tf.extractall(dest, members=members, **options)
        progress.finish()
    finally:
        tf.fileobj = original


class Listing:
    """The listing of a compressed tar unpacks the whole stream once: the cancel is heard during it too."""
    def __init__(self, stream, stopped):
        self.stream, self.stopped = stream, stopped

    def read(self, *args):
        if self.stopped():
            raise RuntimeError(tr('Extraction annulée', 'Extraction cancelled'))
        return self.stream.read(*args)

    def __getattr__(self, name): return getattr(self.stream, name)


def listed(tf, progress=None):
    """``tf.getmembers()``, stopped by a cancel when ``progress`` can tell one (ArchiveInstallProgress.stopped)."""
    stopped, original = getattr(progress, 'stopped', None), tf.fileobj
    if callable(stopped):
        tf.fileobj = Listing(original, stopped)
    try:
        return tf.getmembers()
    finally:
        tf.fileobj = original
