"""Recognise the pinned private loader and mapped program, never a forged comm."""
import hashlib
import json
import os
import stat
from pathlib import Path
from .bubblewrap_assets import PACKAGES
from .bubblewrap_runtime import LOADER,BINARY,VERSION

LOADER_SHA='c8438e4fde1934e61c88311633f00949ff645d5c04cdb8671fa3d78164d2f307'
BWRAP_SHA='573236e5328ac2ebb08f59ae3a9805b4f8d12bdef14be8af4450d5463294985f'

def _verified(path,expected,uid):
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 try:
  item=os.fstat(fd)
  if item.st_uid!=uid or not stat.S_ISREG(item.st_mode) or item.st_size>4*1024*1024:return None
  h=hashlib.sha256()
  while chunk:=os.read(fd,1024*1024):h.update(chunk)
  if h.hexdigest()!=expected:return None
  return item
 finally:os.close(fd)

def managed_bwrap_init(proc,uid):
 try:
  argv=proc.joinpath('cmdline').read_bytes().split(b'\0')
  if len(argv)<5 or argv[1]!=b'--library-path':return False
  binary=Path(os.fsdecode(argv[3]));root=binary.parents[4]
  if not binary.is_absolute() or binary!=root/BINARY or root.parent.name!='versions' or root.parent.parent.name!='bubblewrap-managed':return False
  if os.fsdecode(argv[0])!=str(root/LOADER):return False
  # A correct path/name or a printed version is insufficient.
  loader=_verified(root/LOADER,LOADER_SHA,uid);program=_verified(binary,BWRAP_SHA,uid)
  running=proc.joinpath('exe').stat()
  if not loader or not program or (loader.st_dev,loader.st_ino)!=(running.st_dev,running.st_ino):return False
  receipt=json.loads(root.joinpath('.gamedeck-runtime.json').read_text())
  recipe=hashlib.sha256(json.dumps(PACKAGES,sort_keys=True).encode()).hexdigest()
  if receipt!={'tool':'bubblewrap','version':VERSION,'asset_sha256':recipe}:return False
  return mapped_program(proc,root/LOADER,binary,loader,program)
 except (OSError,ValueError,IndexError,TypeError,UnicodeError):pass
 return False


def mapped_program(proc,loader_path,binary,loader,program):
 # Btrfs may expose a subvolume st_dev and a different backing device in maps.
 if program.st_dev!=loader.st_dev:return False
 rows=proc.joinpath('maps').read_text().splitlines()
 if len(rows)>4096:return False
 loader_devices=set();program_devices=set()
 for line in rows:
  fields=line.split(maxsplit=5)
  if len(fields)!=6 or 'x' not in fields[1]:continue
  device=tuple(int(x,16) for x in fields[3].split(':'))
  inode=int(fields[4]);path=fields[5]
  if path==str(loader_path) and inode==loader.st_ino:loader_devices.add(device)
  if path==str(binary) and inode==program.st_ino:program_devices.add(device)
 return len(loader_devices)==1 and loader_devices==program_devices
