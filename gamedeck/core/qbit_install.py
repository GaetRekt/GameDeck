"""Stable qBittorrent install facade."""
from .qbit_install_binary import QbitInstallBinaryMixin
from .qbit_install_service import QbitInstallServiceMixin
from .qbit_transaction import QbitInstallTransactionMixin


class QbitInstallMixin(QbitInstallBinaryMixin, QbitInstallServiceMixin, QbitInstallTransactionMixin):
    pass


__all__ = ["QbitInstallMixin"]
