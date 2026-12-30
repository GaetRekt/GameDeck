"""Attest the real private Xvfb executable; no comm spoof or namespace bypass."""
import json
import os
from pathlib import Path
from .private_runtime_identity import _verified,mapped_program
from .xvfb_assets import RECIPE,LOADER,BINARY,VERSION,fingerprint

def managed_xvfb(proc,uid):
 try:
  argv=proc.joinpath('cmdline').read_bytes().split(b'\0')
  if len(argv)<5 or argv[1]!=b'--library-path':return False
  binary=Path(os.fsdecode(argv[3]));root=binary.parents[3]
  if not binary.is_absolute() or binary!=root/BINARY or root.parent.name!='versions' or root.parent.parent.name!='xvfb-managed':return False
  if os.fsdecode(argv[0])!=str(root/LOADER):return False
  loader=_verified(root/LOADER,RECIPE['loader_sha256'],uid);program=_verified(binary,RECIPE['xvfb_sha256'],uid)
  running=proc.joinpath('exe').stat()
  if not loader or not program or (loader.st_dev,loader.st_ino)!=(running.st_dev,running.st_ino):return False
  receipt=json.loads(root.joinpath('.gamedeck-runtime.json').read_text())
  if receipt!={'tool':'xvfb','version':VERSION,'asset_sha256':fingerprint()}:return False
  return mapped_program(proc,root/LOADER,binary,loader,program)
 except (OSError,ValueError,IndexError,TypeError,UnicodeError):return False
