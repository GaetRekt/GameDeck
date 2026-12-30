"""Bounded seekable DEB data members; no dpkg and no full-payload bytes copy."""
import os
import stat
from contextlib import contextmanager
from .i18n import tr

class MemberSlice:
 def __init__(self,stream,start,size,check):
  self.stream,self.start,self.size,self.check=stream,start,size,check;self.position=0
 @property
 def closed(self):return self.stream.closed
 def tell(self):return self.position
 def seekable(self):return True
 def readable(self):return True
 def seek(self,offset,whence=os.SEEK_SET):
  position=offset if whence==os.SEEK_SET else self.position+offset if whence==os.SEEK_CUR else self.size+offset if whence==os.SEEK_END else -1
  if position<0 or position>self.size:raise ValueError(tr('Lecture DEB hors membre', 'DEB read outside a member'))
  self.position=position;return position
 def read(self,size=-1):
  self.check()
  count=self.size-self.position if size is None or size<0 else min(size,self.size-self.position)
  self.stream.seek(self.start+self.position);data=self.stream.read(count)
  if len(data)!=count:raise RuntimeError(tr('DEB : membre tronqué pendant la lecture', 'DEB: member truncated while reading'))
  self.position+=len(data);return data

@contextmanager
def data_stream(path,check,*,max_compressed=8*1024*1024):
 check();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 with os.fdopen(fd,'rb') as stream:
  info=os.fstat(stream.fileno())
  if not stat.S_ISREG(info.st_mode):raise RuntimeError(tr('DEB : fichier régulier requis', 'DEB: regular file required'))
  if info.st_size>max_compressed:raise RuntimeError(tr('DEB : taille compressée excessive', 'DEB: compressed size too large'))
  if stream.read(8)!=b'!<arch>\n':raise RuntimeError(tr('DEB : en-tête ar invalide', 'DEB: invalid ar header'))
  data=None
  for expected in ('debian-binary','control.tar.xz','data.tar.xz'):
   check();header=stream.read(60)
   try:
    if len(header)!=60 or header[58:]!=b'\x60\n':raise ValueError()
    name=header[:16].decode('ascii').strip().removesuffix('/')
    raw_size=header[48:58].strip()
    if not raw_size.isdigit():raise ValueError()
    size=int(raw_size)
   except (ValueError,UnicodeError) as ex:raise RuntimeError(tr('DEB : membre ar invalide', 'DEB: invalid ar member')) from ex
   start=stream.tell();end=start+size
   if end>info.st_size:raise RuntimeError(tr('DEB : membre ar tronqué', 'DEB: truncated ar member'))
   if name!=expected:raise RuntimeError(tr('DEB : format ou compression non pris en charge par la recette', 'DEB: format or compression not supported by the recipe'))
   if name=='debian-binary' and (size!=4 or stream.read(4)!=b'2.0\n'):raise RuntimeError(tr('DEB : version non prise en charge', 'DEB: unsupported version'))
   if name=='data.tar.xz':data=(start,size)
   stream.seek(end)
   if size%2 and stream.read(1)!=b'\n':raise RuntimeError(tr('DEB : alignement ar tronqué', 'DEB: truncated ar alignment'))
  if stream.tell()!=info.st_size:raise RuntimeError('DEB : membres inattendus')
  yield MemberSlice(stream,*data,check)
