"""Stable public metadata domain façade."""
from .metadata_jobs import MetadataJobsMixin
from .metadata_external import MetadataExternalMixin
from .metadata_store import MetadataStoreMixin
from .metadata_diagnostics import MetadataDiagnosticsMixin


class MetadataDomain(MetadataDiagnosticsMixin, MetadataJobsMixin, MetadataExternalMixin, MetadataStoreMixin):
    pass
