"""Facade composing rootless managed dependency installers."""
from .dependency_bubblewrap import DependencyBubblewrapMixin
from .dependency_xvfb import DependencyXvfbMixin
from .dependency_python import DependencyPythonMixin
from .dependency_zipapp import DependencyZipappMixin
from .dependency_butler import DependencyButlerMixin
from .dependency_gogdl import DependencyGogdlMixin
from .dependency_proton import DependencyProtonMixin
from .dependency_umu import DependencyUmuMixin
from .dependency_sevenzip import DependencySevenZipMixin


class DependencyToolInstallMixin(
    DependencyXvfbMixin, DependencyBubblewrapMixin, DependencyPythonMixin, DependencyZipappMixin,
    DependencySevenZipMixin,
    DependencyButlerMixin,
    DependencyProtonMixin,
    DependencyUmuMixin,
    DependencyGogdlMixin,
):
    pass
