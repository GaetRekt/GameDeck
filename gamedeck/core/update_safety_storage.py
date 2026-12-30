from .update_safety_storage_io import UpdateSafetyStorageIOMixin
from .update_safety_storage_plan import UpdateSafetyStoragePlanMixin
from .update_safety_storage_lock import UpdateSafetyStorageLockMixin


class UpdateSafetyStorageMixin(UpdateSafetyStorageIOMixin, UpdateSafetyStoragePlanMixin, UpdateSafetyStorageLockMixin):
    """Stable storage façade for rollback-safe updates."""
    pass
