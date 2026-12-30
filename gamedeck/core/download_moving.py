"""The figures of a download that move several times a second: shown from memory, written every few seconds.

The state file was written, flushed to the disk and read again 250 times a minute for one download. Anything else — a
status, an error, an address — is written at once, with the figures held back. After a power cut the file itself says
how far it is.
"""
import threading
import time

from .download_common import FINISHED

MOVING = frozenset({'downloaded', 'size', 'dlspeed', 'eta', 'progress', 'progress_indeterminate', 'last_progress_at'})
WRITE_EVERY_S = 7.0


class DownloadMovingMixin:
    def _moving(self):
        """(lock, {id: figures not written yet}, {id: when they were last written}, {id: status})"""
        held = self.__dict__.get('_moving_state')
        return held if held is not None else self.__dict__.setdefault('_moving_state', (threading.RLock(), {}, {}, {}))

    def _told(self, did, status):
        self._moving()[3][did] = status

    def status_of(self, did):
        """The status of a download of this session, without reading the file; None when it is not known here."""
        return self._moving()[3].get(did)

    def list(self):
        lock, held, _, _ = self._moving()
        rows = self.store.load()
        with lock:
            for row in rows if held else ():
                if row.get('id') in held:
                    row.update(held[row['id']])
        return rows

    def _to_write(self, did, changes):
        """What must be written now for these changes, or None: held in memory until the next write."""
        lock, held, written, statuses = self._moving()
        with lock:
            if 'status' in changes:
                statuses[did] = changes['status']
            now = time.monotonic()
            if MOVING.issuperset(changes) and did in written and now - written[did] < WRITE_EVERY_S:
                held.setdefault(did, {}).update(changes)
                return None
            changes = {**held.pop(did, {}), **changes}
            if changes.get('status') in FINISHED:
                written.pop(did, None)
            else:
                written[did] = now
        return changes
