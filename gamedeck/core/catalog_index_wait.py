"""Cancelable settling owns no mutable access to an index builder's snapshot."""
import threading
import time
from types import SimpleNamespace
from .runtime_metrics import count


def register(owner):
    token=SimpleNamespace(cancel=threading.Event(),done=threading.Event())
    previous=getattr(owner,'_index_waiter',None)
    if previous is not None:previous.cancel.set()
    owner._index_waiter=token
    return token


def retire_pending(owner):
    token=getattr(owner,'_index_waiter',None)
    if token is None:return
    token.cancel.set()
    # A running SQLite writer is an immutable borrower; never mutate its tree.
    # Wait only a bounded interval for a still-settling worker to release its box.
    token.done.wait(.1)


def settled(owner,key,delay,token):
    from .catalog_sqlite import file_key
    deadline=time.monotonic()+max(0.,float(delay))
    while True:
        stop=getattr(owner,'cancel_event',None)
        if token.cancel.is_set() or (stop is not None and stop.is_set()):
            count('catalog.index_wait_cancelled');return False
        try:
            if file_key(owner.store.path)!=key:
                count('catalog.index_wait_obsolete');return False
        except OSError:return False
        remaining=deadline-time.monotonic()
        if remaining<=0:return True
        token.cancel.wait(min(.05,remaining))


def finish(owner,token):
    token.done.set()
    if getattr(owner,'_index_waiter',None) is token:owner._index_waiter=None
