"""Public metadata matching facade.

The heavy controller-facing worker lives in :mod:`metadata_match_worker` so the
service entry point stays reviewable while the historical import and function
name remain stable.
"""
from .metadata_match_worker import start_catalog_auto_match_locked as _start_catalog_auto_match_locked_impl


def start_catalog_auto_match_locked(self, limit=0, force=False):
    return _start_catalog_auto_match_locked_impl(self, limit, force)
