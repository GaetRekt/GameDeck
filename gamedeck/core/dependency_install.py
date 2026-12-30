"""Public dependency-install composition facade."""
from .dependency_tools import DependencyToolInstallMixin
from .dependency_jobs import DependencyJobMixin

class DependencyInstallMixin(DependencyToolInstallMixin, DependencyJobMixin):
    pass
