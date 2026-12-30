"""Cross-instance lease for one direct-transfer staging directory."""
import hashlib
import time
from pathlib import Path

from .operation_lock import OperationLock


def acquire_direct_worker_lock(root, jid, stopped, *, attempts=120, delay=.25):
    key=hashlib.sha256(str(jid or '').encode('utf-8','replace')).hexdigest()[:32]
    path=Path(root)/'.locks'/f'{key}.lock'
    for _ in range(max(1,int(attempts))):
        if stopped():return None
        lease=OperationLock.try_acquire(path,metadata=f'direct={key}')
        if lease:return lease
        time.sleep(max(.05,float(delay)))
    return None
