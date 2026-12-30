from .catalog_read_base import CatalogReadBaseMixin
from .catalog_read_install import CatalogReadInstallMixin
from .catalog_read_appid import CatalogReadAppIdMixin


class CatalogReadMixin(CatalogReadInstallMixin, CatalogReadAppIdMixin, CatalogReadBaseMixin):
    """Stable catalogue read façade composed from focused read/reconcile/AppID mixins."""
    pass
