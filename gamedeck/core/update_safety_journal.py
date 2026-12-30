"""Stable update-journal facade."""
from .update_safety_journal_io import UpdateSafetyJournalIOMixin
from .update_safety_rollback import UpdateSafetyRollbackMixin


class UpdateSafetyJournalMixin(UpdateSafetyRollbackMixin, UpdateSafetyJournalIOMixin):
    pass


__all__ = ["UpdateSafetyJournalMixin"]
