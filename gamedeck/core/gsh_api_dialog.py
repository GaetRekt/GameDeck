"""Continuity between successive RPCs of one user dialogue (release choices, then install).

Each RPC is its own operation; the ones about the same catalogue entry within a short
window share a random ``dialogId``. The subject stays in this private map and never
enters the diagnostic ring.
"""
import threading
import time
import uuid
from collections import OrderedDict

DIALOG_TTL_S = 900.0
DIALOG_MAX = 32
_LOCK = threading.Lock()
_DIALOGS = OrderedDict()


def dialog_id(subject, now=None):
    """Random id shared by the operations on ``subject`` within the window; '' without subject."""
    if not isinstance(subject, str) or not subject or len(subject) > 256:
        return ''
    now = time.monotonic() if now is None else now
    with _LOCK:
        known = _DIALOGS.get(subject)
        value = known[0] if known and now - known[1] <= DIALOG_TTL_S else uuid.uuid4().hex
        _DIALOGS[subject] = (value, now)
        _DIALOGS.move_to_end(subject)
        while len(_DIALOGS) > DIALOG_MAX:
            _DIALOGS.popitem(last=False)
        return value


def subject_of(fn, args, kwargs):
    """The ``catalog_id`` argument of an operation entry point, when it has one."""
    if 'catalog_id' in kwargs:
        return kwargs['catalog_id']
    names = fn.__code__.co_varnames[:fn.__code__.co_argcount]
    return args[names.index('catalog_id')] if 'catalog_id' in names and names.index('catalog_id') < len(args) else None
