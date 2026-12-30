"""Short, cancellable publication into owned runtime directories held by FD."""
import json
import os
import uuid
from contextlib import ExitStack
from pathlib import Path
from .managed_runtime_workspace import directory_fd
from .user_io import safe_atomic_write,safe_read_bytes
from .i18n import tr

def publish(manager,stage,kind,version,asset_sha,binary,text,*,check=None):
 from .managed_runtime_tree import ensure_dir,check_wrapper
 root=manager.tools/(kind+'-managed');ensure_dir(manager,root/'versions');ensure_dir(manager,root/'bin')
 with ExitStack() as stack:
  root_fd=stack.enter_context(directory_fd(root,manager.user))
  anchored=Path('/proc/self/fd')/str(root_fd)
  versions_fd=stack.enter_context(directory_fd(anchored/'versions',manager.user))
  stage_fd=stack.enter_context(directory_fd(stage))
  destination=anchored/'bin'/binary;check_wrapper(destination,ctx=manager.user)
  try:current=os.readlink('current',dir_fd=root_fd)
  except FileNotFoundError:current=None
  except OSError as ex:raise RuntimeError(tr('État de runtime non géré préservé', 'Unmanaged runtime state kept')) from ex
  if current is not None and (not current.startswith('versions/') or len(Path(current).parts)!=2 or Path(current).name in {'.','..'}):
   raise RuntimeError(tr('État de runtime non géré préservé', 'Unmanaged runtime state kept'))
  # Own private staging is still root-owned here. No user can exchange its entries.
  fd=os.open('.gamedeck-runtime.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644,dir_fd=stage_fd)
  with os.fdopen(fd,'w') as stream:
   json.dump({'tool':kind,'version':version,'asset_sha256':asset_sha},stream);stream.flush()
   if manager.user and manager.user.privileged:os.fchown(stream.fileno(),manager.user.uid,manager.user.gid)
   os.fsync(stream.fileno())
  if manager.user and manager.user.privileged:
   os.fchown(stage_fd,manager.user.uid,manager.user.gid);manager.user._own_tree(stage_fd)
  target=version+'-'+asset_sha[:12]+'-'+uuid.uuid4().hex[:12]
  # No extraction/probe/chown traversal holds the unload barrier.
  with manager._commit_lock:
   (check or manager._check_running)();os.rename(stage,target,dst_dir_fd=versions_fd)
   link='.current-'+uuid.uuid4().hex
   try:
    os.symlink('versions/'+target,link,dir_fd=root_fd)
    previous=safe_read_bytes(destination,ctx=manager.user,max_bytes=4096) if destination.exists() else None
    safe_atomic_write(destination,text.encode(),0o755,ctx=manager.user)
    try:os.replace(link,'current',src_dir_fd=root_fd,dst_dir_fd=root_fd)
    except BaseException:
     if previous is None:destination.unlink(missing_ok=True)
     else:safe_atomic_write(destination,previous,0o755,ctx=manager.user)
     raise
   finally:
    try:os.unlink(link,dir_fd=root_fd)
    except FileNotFoundError:pass
 return {'ok':True,'path':str(root/'bin'/binary),'version':version,'managed':True}
