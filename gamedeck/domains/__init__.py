"""Domain mixins backing :class:`gamedeck.app.GameDeckApp`."""
from .control import ControlDomain
from .catalog import CatalogDomain
from .metadata import MetadataDomain
from .installations import InstallationDomain
from .backups import BackupDomain
from .updates import UpdateDomain
from .diagnostics import DiagnosticsDomain
from .certification import CertificationDomain
__all__=["ControlDomain","CatalogDomain","MetadataDomain","InstallationDomain","BackupDomain","UpdateDomain","DiagnosticsDomain","CertificationDomain"]
