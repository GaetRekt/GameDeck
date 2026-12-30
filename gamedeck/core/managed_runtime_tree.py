"""Publish verified private runtimes without replacing host/other-plugin programs."""
import hashlib
import json
import os
import shlex
import subprocess
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from .operation_lock import OperationLock
from .user_io import safe_read_text
from .probe_failure import summary
from .i18n import tr

MARKER='# GameDeck managed runtime'

def check_user(manager):
 if os.geteuid()==0 and (not manager.user or manager.user.uid==0):
  raise RuntimeError(tr('Utilisateur Decky requis pour vérifier un runtime ; aucune exécution root', 'The Decky user is needed to check a runtime; nothing runs as root'))
 manager._check_running()

def ensure_dir(manager,path):
 if manager.user:manager.user.ensure_dir(path)
 else:Path(path).mkdir(parents=True,exist_ok=True)

def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()

@contextmanager
def tool_lease(manager,kind,check=None):
 check_user(manager);check=check or manager._check_running;deadline=time.monotonic()+120
 while True:
  check()
  lease=OperationLock.try_acquire(manager.tools/f'.{kind}-managed.install.lock',metadata='tool='+kind)
  if lease:break
  check()
  if time.monotonic()>=deadline:raise RuntimeError(tr('Une installation de ce runtime est toujours en cours', 'An installation of this runtime is still under way'))
  time.sleep(.2)
 try:yield
 finally:lease.release()

def check_wrapper(path,ctx=None):
 path=Path(path)
 if path.is_symlink():raise RuntimeError(tr('Lanceur utilisateur lié refusé', 'Linked user launcher refused'))
 if path.exists() and MARKER not in safe_read_text(path,ctx=ctx,max_bytes=4096,errors='replace')[:100]:
  raise RuntimeError(tr('Lanceur non géré préservé ; aucun remplacement', 'Unmanaged launcher kept; nothing replaced'))

def run_probe(manager,cmd):
 check_user(manager)
 run=manager.user.run if manager.user else subprocess.run
 result=run(list(map(str,cmd)),capture_output=True,text=True,timeout=15)
 if result.returncode:raise RuntimeError(tr('Le runtime vérifié ne démarre pas : ', 'The checked runtime does not start: ')+summary(result.stderr or result.stdout))
 manager._check_running()
 return (result.stdout or result.stderr or '').strip()

def wrapper_text(root,executable,python=None,home=None,kind='',current=None):
 root=Path(root);body='#!/bin/sh\n'+MARKER+'\nset -e\n'
 body+='GD_RUNTIME_DIR=$(CDPATH= cd -- '+shlex.quote(str(current or root/'current'))+' && pwd -P)\n'
 if python:
  body+='export XDG_CACHE_HOME='+shlex.quote(str(Path(home)/'.cache/gamedeck'/kind))+'/"${GD_RUNTIME_DIR##*/}"\n'
  body+='exec '+shlex.quote(str(python))+' -I "$GD_RUNTIME_DIR/app.pyz" "$@"\n'
 else:body+='exec "$GD_RUNTIME_DIR/'+executable+'" "$@"\n'
 return body


from .managed_runtime_publish import publish
