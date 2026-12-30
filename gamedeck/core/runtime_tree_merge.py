"""Merge pinned packages into one private tree; publish no links until validated."""
import hashlib
import os
import stat
from pathlib import Path
from .dependency_proton_tar import _resolve_link
from .i18n import tr

class RuntimeTree:
 def __init__(self,root,check,*,max_bytes=512*1024*1024,max_entries=20000):
  self.root=Path(root);self.check=check;self.max_bytes=max_bytes;self.max_entries=max_entries
  self.kinds={};self.links={};self.bytes=0;self.finished=False
  if self.root.is_symlink() or not self.root.is_dir() or any(self.root.iterdir()):
   raise RuntimeError(tr('Fusion de runtime : staging vide et non lié requis', 'Runtime merge: an empty, unlinked staging is needed'))
 def _reserve(self,name,kind):
  if name not in self.kinds and len(self.kinds)>=self.max_entries:raise RuntimeError(tr('Fusion de runtime : budget de fichiers dépassé', 'Runtime merge: file budget exceeded'))
  previous=self.kinds.get(name)
  if previous is not None and previous!=kind:raise RuntimeError(tr('Fusion de runtime : conflit de type ', 'Runtime merge: type conflict ')+name)
  self.kinds[name]=kind
 def _directory(self,name):
  self._reserve(name,'directory');target=self.root/name
  if target.is_symlink() or target.exists() and not target.is_dir():raise RuntimeError(tr('Fusion de runtime : parent non sûr', 'Runtime merge: unsafe parent'))
  target.mkdir(mode=0o755,exist_ok=True)
 def _parents(self,name):
  parts=Path(name).parts
  for length in range(1,len(parts)):self._directory('/'.join(parts[:length]))
 def _hash(self,path):
  value=hashlib.sha256();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
  with os.fdopen(fd,'rb') as source:
   for chunk in iter(lambda:source.read(1024*1024),b''):self.check();value.update(chunk)
  return value.digest()
 def _file(self,source,name,info):
  target=self.root/name;previous=self.kinds.get(name);self._reserve(name,'file')
  if previous is not None:
   if target.is_symlink() or self._hash(source)!=self._hash(target):raise RuntimeError(tr('Fusion de runtime : conflit de contenu ', 'Runtime merge: content conflict ')+name)
   return
  if self.bytes+info.st_size>self.max_bytes:raise RuntimeError(tr('Fusion de runtime : budget en octets dépassé', 'Runtime merge: byte budget exceeded'))
  source_fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
  with os.fdopen(source_fd,'rb') as incoming:
   if not stat.S_ISREG(os.fstat(incoming.fileno()).st_mode):raise RuntimeError(tr('Fusion de runtime : fichier source non régulier', 'Runtime merge: source file not regular'))
   target_fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,info.st_mode&0o755)
   with os.fdopen(target_fd,'wb') as outgoing:
    total=0
    for chunk in iter(lambda:incoming.read(1024*1024),b''):
     self.check();total+=len(chunk)
     if total>info.st_size:raise RuntimeError(tr('Fusion de runtime : fichier source modifié', 'Runtime merge: source file changed'))
     outgoing.write(chunk)
    if total!=info.st_size:raise RuntimeError(tr('Fusion de runtime : fichier source tronqué', 'Runtime merge: source file truncated'))
  self.bytes+=info.st_size
 def add(self,source):
  if self.finished:raise RuntimeError(tr('Fusion de runtime déjà terminée', 'Runtime merge already finished'))
  source=Path(source)
  if source.is_symlink() or not source.is_dir():raise RuntimeError(tr('Fusion de runtime : source non sûre', 'Runtime merge: unsafe source'))
  for path in sorted(source.rglob('*')):
   self.check();name=path.relative_to(source).as_posix();info=path.lstat();self._parents(name)
   if stat.S_ISDIR(info.st_mode):self._directory(name)
   elif stat.S_ISLNK(info.st_mode):
    raw=os.readlink(path)
    if name in self.links and self.links[name]!=raw:raise RuntimeError(tr('Fusion de runtime : conflit de lien ', 'Runtime merge: link conflict ')+name)
    self._reserve(name,'link');self.links[name]=raw
   elif stat.S_ISREG(info.st_mode):self._file(path,name,info)
   else:raise RuntimeError(tr('Fusion de runtime : type non pris en charge', 'Runtime merge: type not supported'))
 def finish(self):
  if self.finished:return
  links={'rootfs/'+name:raw for name,raw in self.links.items()}
  for name,raw in self.links.items():
   self.check()
   if not raw or raw.startswith('/') or '\\' in raw or '\0' in raw:raise RuntimeError(tr('Fusion de runtime : lien dangereux', 'Runtime merge: unsafe link'))
   _resolve_link(['rootfs',*Path(name).parts[:-1],*raw.split('/')],links,'rootfs')
  for name,raw in self.links.items():
   self.check();self._parents(name);os.symlink(raw,self.root/name)
  self.finished=True
