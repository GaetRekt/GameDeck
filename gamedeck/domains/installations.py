"""Stable catalogue installation façade."""
from .installation_transfers import InstallationTransfersDomain
from .installation_install import InstallationInstallMixin
from .installation_verify import InstallationVerifyMixin
from .installation_library import InstallationLibraryMixin
from ..services.target_smoke_job import target_smoke_job


class InstallationDomain(InstallationTransfersDomain, InstallationInstallMixin, InstallationVerifyMixin, InstallationLibraryMixin):
  async def run_target_smoke(self, mode="wait"):
   return await target_smoke_job(self,mode)
