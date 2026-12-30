"""How fast GameDeck downloads while a game runs.

The user chooses it in Settings › Downloads › « While a game runs »: Normal, limited to 2, 5 or 10 MB/s, or paused
(the older ``pause_downloads_while_playing`` switch). The limit is set when a game starts and taken off when the
last one ends, for every engine GameDeck drives:

- **qBittorrent**: its global download limit (Web API ``transfer/setDownloadLimit``). The limit it had before is read
  first and written back at the end; a limit the user set lower in qBittorrent is kept. What was set is written to
  ``play-download-limit.json``, so a plugin restart during a game still gives the old limit back afterwards.
- **built-in HTTP engine** (urllib):data:`RATE`, one budget shared by every direct download, read after each block.
- **aria2**: started once per file, without RPC, with ``--max-overall-download-limit``. When the limit changes while a
  file comes, aria2 is asked to leave — it writes its control file — and started again with the new limit: the file
  goes on from the pieces it has (download_aria_runner).
"""
import threading
import time

from .i18n import tr

CHOICES = (0, 2, 5, 10)            # MB/s while a game runs; 0 = no limit
MB = 1024 * 1024


def choice(value) -> int:
    """The stored limit: one of :data:`CHOICES`, anything else is « no limit »."""
    try:
        n = int(str(value).strip()) if not isinstance(value, bool) else 0
    except (TypeError, ValueError):
        return 0
    return n if n in CHOICES else 0


class RateLimit:
    """A byte budget per second shared by threads: each block reserves its time slot, the caller waits until it."""

    def __init__(self, clock=time.monotonic):
        self._lock = threading.Lock()
        self._clock = clock
        self._rate = 0
        self._next = 0.0

    @property
    def rate(self) -> int:
        return self._rate

    def set(self, bytes_per_second) -> None:
        with self._lock:
            self._rate = max(0, int(bytes_per_second or 0))
            self._next = self._clock()

    def delay(self, count) -> float:
        """Seconds the caller should wait after ``count`` bytes so that all callers together stay under the rate."""
        with self._lock:
            if self._rate <= 0 or count <= 0:
                return 0.0
            now = self._clock()
            start = max(now, self._next)
            self._next = start + count / self._rate
            return max(0.0, self._next - now)

    def aria2_args(self) -> list:
        return [f'--max-overall-download-limit={self._rate}'] if self._rate > 0 else []


RATE = RateLimit()


class PlayLimit:
    """Sets and takes off the « while a game runs » limit on qBittorrent and the built-in engine."""

    def __init__(self, store, qbit_client, log=None, rate=RATE):
        self.store = store            # JsonStore: {} or {'applied': bytes/s, 'qbit_previous': bytes/s or None}
        self.qbit_client = qbit_client
        self.log = log or (lambda level, text: None)
        self.rate = rate
        self._lock = threading.Lock()

    def state(self) -> dict:
        try:
            raw = self.store.load()
        except Exception:
            raw = None
        return dict(raw) if isinstance(raw, dict) else {}

    def _save(self, state) -> None:
        try:
            self.store.save(state)
        except Exception as exc:
            self.log('warning', tr(f'limite en jeu non enregistrée ({type(exc).__name__})', f'in-game limit not saved ({type(exc).__name__})'))

    def apply(self, megabytes) -> dict:
        """Set the limit (0 takes it off). Safe to call again while the same game runs."""
        limit = choice(megabytes) * MB
        if not limit:
            return self.restore()
        with self._lock:
            self.rate.set(limit)
            state = self.state()
            try:
                client = self.qbit_client()
                if 'qbit_previous' not in state or state.get('qbit_previous') is None:
                    state['qbit_previous'] = max(0, int(client.download_limit() or 0))
                previous = int(state.get('qbit_previous') or 0)
                # A lower limit the user set in qBittorrent stays: this setting never makes a download faster.
                client.set_download_limit(min(previous, limit) if previous else limit)
                state['applied'] = limit
                self._save(state)
                return {'ok': True, 'limit': limit, 'qbit': True}
            except Exception as exc:
                state['applied'] = limit
                self._save(state)
                self.log('warning', tr(f'limite du téléchargeur en jeu non posée ({type(exc).__name__})', f'in-game downloader limit not set ({type(exc).__name__})'))
                return {'ok': True, 'limit': limit, 'qbit': False}

    def restore(self) -> dict:
        """Take the limit off and give qBittorrent its own limit back. Kept for later when qBittorrent does not answer."""
        with self._lock:
            self.rate.set(0)
            state = self.state()
            if not state:
                return {'ok': True, 'restored': False}
            previous = state.get('qbit_previous')
            if previous is not None:
                try:
                    self.qbit_client().set_download_limit(max(0, int(previous)))
                except Exception as exc:
                    self.log('warning', tr(f'limite du téléchargeur d’avant la partie non rétablie ({type(exc).__name__})', f'downloader limit from before the game not restored ({type(exc).__name__})'))
                    return {'ok': False, 'restored': False}
            self._save({})
            return {'ok': True, 'restored': True}

    def pending(self) -> bool:
        return bool(self.state())
