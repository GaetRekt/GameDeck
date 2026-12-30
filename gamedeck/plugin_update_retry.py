"""When an automatic installation of the plugin that failed is tried again: every minute, it downloaded the archive each
time to refuse it for the same reason."""
import time

RETRY_S = (15 * 60, 3600, 6 * 3600)   # Tried again after each, then left until another version, repository or key


class FailedInstall:
    def __init__(self):
        self.what, self.tries, self.next = None, 0, 0.0

    def holds(self, what):
        """Whether ``what`` — this version, from this repository, under this key — failed and must wait."""
        return self.what == what and self.what is not None and (self.next is None or time.monotonic() < self.next)

    def note(self, what):
        """Notes a failure. True when it has to be told: once for a version."""
        first = self.what != what
        self.tries = 1 if first else self.tries + 1
        self.what, self.next = what, time.monotonic() + RETRY_S[self.tries - 1] if self.tries <= len(RETRY_S) else None
        return first
