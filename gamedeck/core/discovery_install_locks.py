"""Bounded, stop-aware lock acquisition for explicit Store commits."""
from contextlib import contextmanager
import time
from .i18n import tr


@contextmanager
def commit_locks(app, *locks, timeout=1.0):
    held=[];deadline=time.monotonic()+timeout
    def check():
        stop=getattr(app.catalog,'cancel_event',None)
        if app._metadata_shutdown.is_set() or (stop and stop.is_set()):raise RuntimeError(tr('Le Catalogue est en cours d’arrêt', 'The Catalog is shutting down'))
    try:
        for lock in locks:
            while True:
                check();remaining=deadline-time.monotonic()
                if remaining<=0:raise RuntimeError(tr('Catalogue occupé ; réessayer dans quelques secondes', 'Catalog busy; try again in a few seconds'))
                if lock.acquire(timeout=min(.05,remaining)):
                    held.append(lock);break
        check()
        yield
    finally:
        for lock in reversed(held):lock.release()


def file_generation(path):
    try:
        st=path.lstat()
        return st.st_dev,st.st_ino,st.st_mtime_ns,st.st_size,st.st_mode
    except FileNotFoundError:return None
