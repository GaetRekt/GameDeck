"""Public qBittorrent runtime facade.

Backup/restore, status projection and process control are split into focused
mixins while QbitRuntimeMixin remains the stable composition seam used by
QbitManager and historical tests.
"""
from .qbit_backup import QbitBackupMixin
from .qbit_status import QbitStatusMixin
from .qbit_control import QbitControlMixin

class QbitRuntimeMixin(QbitBackupMixin, QbitStatusMixin, QbitControlMixin):
    pass
