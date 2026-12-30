"""Public update/rollback façade for :class:`TorrentPipeline`."""
from .torrent_update_overlay import TorrentUpdateOverlayMixin
from .torrent_update_history import TorrentUpdateHistoryMixin
from .torrent_update_archive import TorrentUpdateArchiveMixin
from .torrent_update_target import TorrentUpdateTargetMixin


class TorrentUpdateMixin(
    TorrentUpdateOverlayMixin,
    TorrentUpdateHistoryMixin,
    TorrentUpdateArchiveMixin,
    TorrentUpdateTargetMixin,
):
    """Compatibility façade keeping the historical TorrentUpdateMixin import stable."""
