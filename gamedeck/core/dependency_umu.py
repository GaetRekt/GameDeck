"""Official prebuilt UMU: no host compiler or package manager required."""
class DependencyUmuMixin:
    def _install_umu(self):return self._install_zipapp('umu')
