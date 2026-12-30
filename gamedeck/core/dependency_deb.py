"""Validate pinned DEB payloads before writing into a private staging root."""
import copy
import tarfile
from .dependency_proton_tar import extract_proton
from .deb_archive import data_stream
from .i18n import tr

def extract_package(archive,target,check,*,max_unpacked=64*1024*1024,max_compressed=8*1024*1024,symlink_relocations=None):
 """Transform canonical ./ paths into one private root for the audited extractor."""
 check()
 try:
  with data_stream(archive,check,max_compressed=max_compressed) as payload,tarfile.open(fileobj=payload,mode='r:xz') as tf:
   members=[];total=0
   while (original:=tf.next()) is not None:
    check()
    if len(members)>=10000:raise RuntimeError(tr('DEB : trop de fichiers', 'DEB: too many files'))
    member=copy.copy(original);name=member.name
    if name in {'.','./'}:name=''
    elif name.startswith('./'):name=name[2:]
    if name.startswith('/') or '\\' in name or any(p in {'.','..',''} for p in name.split('/')) and name:
     raise RuntimeError(tr('DEB : chemin invalide', 'DEB: invalid path'))
    if member.issym():member.linkname=(symlink_relocations or {}).get((name,member.linkname),member.linkname)
    member.name='payload'+('/'+name if name else '')
    total+=max(0,member.size) if member.isfile() else 0
    if total>max_unpacked:raise RuntimeError(tr('DEB : taille décompressée excessive', 'DEB: unpacked size too large'))
    members.append(member)
   tf.members=members;check()
   return extract_proton(tf,target,'payload',max_files=10000,max_unpacked=max_unpacked)
 except (tarfile.TarError,EOFError) as ex:raise RuntimeError(tr('DEB : archive de données invalide', 'DEB: invalid data archive')) from ex
