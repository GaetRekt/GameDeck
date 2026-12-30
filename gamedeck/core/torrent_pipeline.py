"""qBittorrent -> analyse -> install bridge (generic, for authorized content).

Job lifecycle
-------------
queued -> downloading <-> paused -> ready -> (needs-selection) -> installing -> installed
    | awaiting-finalize -> installed | installer-launched
cancelled / error / torrent-error are terminal or recoverable error states.

Only *transfer* states are driven by qBittorrent polling; once GameDeck has
started working on the payload, polling never overwrites the job status.
"""
import os
import shutil
import subprocess

from .torrent_analyzer import PayloadAnalyzerBase
from .torrent_state import TorrentStateMixin
from .torrent_transfer import TorrentTransferMixin
from .torrent_install import TorrentInstallMixin
from .torrent_update import TorrentUpdateMixin
from .torrent_shared import (
    _ARCHIVES, _TAR_SUFFIXES, _INSTALL_NAMES, _HELPER_EXE_RE, _SKIP_NAMES,
    _WINE_STUB_DIRS, _SYSTEM_TOP, MAX_STORED_CANDIDATES, MAX_ARCHIVE_ENTRIES,
    MAX_ARCHIVE_UNPACKED, MAX_ARCHIVE_FILE, MAX_ARCHIVE_RATIO, ARCHIVE_RESERVE_BYTES,
    _slim, _friendly_7z_error, TRANSFER_STATES, TERMINAL_STATES,
)


class PayloadAnalyzer(PayloadAnalyzerBase):
    """Public compatibility type; implementation lives in :mod:`torrent_analyzer`."""


class TorrentPipeline(TorrentStateMixin, TorrentTransferMixin, TorrentUpdateMixin, TorrentInstallMixin):
    COMPLETE_STATES = {'uploading', 'pausedUP', 'queuedUP', 'stalledUP', 'checkingUP', 'forcedUP', 'stoppedUP'}
    PAUSED_STATES = {'pausedDL', 'stoppedDL'}
    ERROR_STATES = {'error', 'missingFiles'}

    def __init__(self, path, home, qbit, installer, library, launcher, compat, settings, logs=None, catalog=None, user_context=None):
        self._init_pipeline_state(
            path, home, qbit, installer, library, launcher, compat, settings,
            logs=logs, catalog=catalog, user_context=user_context,
        )

    def pause(self, jid):
        """A direct download is held and taken up again too; a torrent goes to qBittorrent as before."""
        from .torrent_direct_hold import pause; return pause(self, jid, super().pause)

    def resume(self, jid):
        from .torrent_direct_hold import resume; return resume(self, jid, super().resume)

    @staticmethod
    def _swap_dir(src, final):
        from .torrent_archive import swap_dir
        return swap_dir(src, final, replace=os.replace)

    @classmethod
    def _safe_extract(cls, archive, dest, runner=None, password='', progress=None, popen=None, ensure_seven=None):
        from .torrent_archive import safe_extract
        return safe_extract(cls, archive, dest, runner, password=password, progress=progress, popen=popen, which=shutil.which, run=subprocess.run, ensure_seven=ensure_seven)
