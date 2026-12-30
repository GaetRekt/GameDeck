"""Official prebuilt GOGDL; host/Heroic installs and their caches stay untouched."""
class DependencyGogdlMixin:
    def _install_gogdl(self):return self._install_zipapp('gogdl')
