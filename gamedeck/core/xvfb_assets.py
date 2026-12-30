"""Pinned official payloads and our auditable, target-independent XKB helper."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from .portable_tool_assets import PYTHON_VERSION,PYTHON_BUILD,PYTHON_SHA
from .i18n import tr

DATA=Path(__file__).resolve().parents[1]/'runtime_data'
RECIPE=json.loads(DATA.joinpath('xvfb-amd64.json').read_text())
VERSION=RECIPE['version']
PYTHON_ARCHIVE_SIZE=35596130
PACKAGES=RECIPE['packages']
LOADER='rootfs/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2'
BINARY='rootfs/usr/bin/Xvfb'
EGL='rootfs/usr/lib/x86_64-linux-gnu/libEGL.so.1'
EGL_VENDORS='rootfs/usr/share/glvnd/egl_vendor.d'

def fingerprint():
 return hashlib.sha256(json.dumps({'xvfb':RECIPE,'python':[PYTHON_VERSION,PYTHON_BUILD,PYTHON_SHA['x86_64'],PYTHON_ARCHIVE_SIZE]},sort_keys=True).encode()).hexdigest()

def validate():
 if RECIPE.get('schema')!=1 or RECIPE.get('architecture')!='x86_64' or len(PACKAGES)!=87:raise RuntimeError(tr('Recette Xvfb invalide', 'Invalid Xvfb recipe'))
 names=set();total=0
 for item in PACKAGES:
  url=urlsplit(item['url']);name=item['name']
  if name in names or not re.fullmatch('[a-z0-9+.-]+',name):raise RuntimeError(tr('Paquet Xvfb dupliqué ou invalide', 'Duplicated or invalid Xvfb package'))
  if url.scheme!='https' or url.hostname not in {'deb.debian.org','security.debian.org'} or url.username or url.password or url.query or url.fragment:raise RuntimeError(tr('Origine Xvfb invalide', 'Invalid Xvfb origin'))
  if not re.fullmatch('[0-9a-f]{64}',item['sha256']) or not 0<item['size']<=64*1024*1024:raise RuntimeError(tr('Budget ou empreinte Xvfb invalide', 'Invalid Xvfb budget or checksum'))
  names.add(name);total+=item['size']
 if total>96*1024*1024:raise RuntimeError(tr('Budget de téléchargement Xvfb dépassé', 'Xvfb download budget exceeded'))
 for name,key in [('xkb-relocation.c','helper_source_sha256'),('xkb-relocation-x86_64.so','helper_sha256')]:
  if hashlib.sha256(DATA.joinpath(name).read_bytes()).hexdigest()!=RECIPE[key]:raise RuntimeError(tr('Helper XKB non conforme', 'XKB helper does not match'))
 return total
