"""FD-anchored extraction; root staging stays unwritable until verified publication."""
import os
import shutil
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path
from .i18n import tr

@contextmanager
def directory_fd(path,ctx=None):
 fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
 try:
  if ctx and ctx.privileged and os.fstat(fd).st_uid!=ctx.uid:raise PermissionError(tr('Dossier de runtime non détenu par l’utilisateur', 'Runtime folder not owned by the user'))
  yield fd
 finally:os.close(fd)

class Workspace:
 def __init__(self,tools,prefix):
  self.real=Path(tempfile.mkdtemp(prefix=prefix,dir=tools));self.fd=None
 def __enter__(self):
  self.fd=os.open(self.real,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
  self.identity=(os.fstat(self.fd).st_dev,os.fstat(self.fd).st_ino)
  self.path=Path('/proc/self/fd')/str(self.fd)
  return self
 def verify(self):
  try:entry=self.real.lstat()
  except OSError as ex:raise RuntimeError(tr('Dossier temporaire déplacé ; installation interrompue', 'Temporary folder moved; installation interrupted')) from ex
  if not stat.S_ISDIR(entry.st_mode) or (entry.st_dev,entry.st_ino)!=self.identity:
   raise RuntimeError(tr('Dossier temporaire remplacé ; installation interrompue', 'Temporary folder replaced; installation interrupted'))
 def prepare_probe(self):
  self.verify();os.fchmod(self.fd,0o755)
 def __exit__(self,*_):
  try:
   # Never follow a new path planted under our old staging name, even at cleanup.
   # Btrfs can keep an empty view on an FD opened before the payload was
   # created. Reopen "." relative to that held inode, never through its pathname.
   scan=os.open('.',os.O_RDONLY|os.O_DIRECTORY|os.O_CLOEXEC,dir_fd=self.fd)
   try:names=os.listdir(scan)
   finally:os.close(scan)
   for name in names:
    try:
     entry=os.stat(name,dir_fd=self.fd,follow_symlinks=False)
     if stat.S_ISDIR(entry.st_mode):shutil.rmtree(name,dir_fd=self.fd)
     else:os.unlink(name,dir_fd=self.fd)
    except FileNotFoundError:pass
   try:self.verify()
   except RuntimeError:return False
   os.rmdir(self.real)
  finally:os.close(self.fd)
  return False
