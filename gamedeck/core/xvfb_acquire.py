"""Stream, validate and merge official archives inside FD-anchored staging."""
import shutil
import tarfile
import tempfile
from pathlib import Path
from urllib.parse import quote
from . import xvfb_assets as assets
from .xvfb_runtime import entry,xkb_helper
from .portable_tool_assets import PYTHON_VERSION,PYTHON_BUILD,PYTHON_SHA
from .managed_runtime_tree import digest
from .dependency_deb import extract_package
from .dependency_proton_tar import extract_proton
from .runtime_tree_merge import RuntimeTree
from .deb_archive import MemberSlice
from .i18n import tr

def seal_gl(stage):
 """GLX is answered by the runtime's own dispatcher with no vendor: nothing of the host's GL stack enters the server."""
 if not (stage/assets.EGL).is_file():raise RuntimeError(tr('Répartiteur EGL privé absent du runtime Xvfb', 'Private EGL dispatcher missing from the Xvfb runtime'))
 vendors=stage/assets.EGL_VENDORS;vendors.mkdir(parents=True,exist_ok=True)
 if any(vendors.iterdir()):raise RuntimeError(tr('Fournisseur EGL inattendu dans le runtime Xvfb', 'Unexpected EGL vendor in the Xvfb runtime'))

def assemble(manager,work,stage,check,progress):
 total=assets.validate()+assets.PYTHON_ARCHIVE_SIZE;done=0
 if shutil.disk_usage(work).free<1024*1024*1024:raise RuntimeError(tr('1 Go libre est nécessaire pour préparer l’écran caché de l’installation', '1 GB free is needed to prepare the install’s hidden screen'))
 rootfs=stage/'rootfs';rootfs.mkdir();tree=RuntimeTree(rootfs,check)
 def update(count,_total):
  check()
  if progress:progress(done+count,total)
 for asset in assets.PACKAGES:
  check();archive=work/'package.deb'
  manager._download_https(asset['url'],archive,timeout=45,max_bytes=asset['size'],progress=update)
  if archive.stat().st_size!=asset['size'] or digest(archive)!=asset['sha256']:raise RuntimeError(tr('Xvfb téléchargé ne correspond pas à la version attendue : ', 'The downloaded Xvfb is not the expected version: ')+asset['name'])
  with tempfile.TemporaryDirectory(prefix='payload-',dir=work) as directory:
   relocation={('usr/share/X11/rgb.txt','/etc/X11/rgb.txt'):'../../../etc/X11/rgb.txt'} if asset['name']=='x11-common' else None
   extract_package(archive,Path(directory),check,max_compressed=64*1024*1024,max_unpacked=256*1024*1024,symlink_relocations=relocation)
   tree.add(Path(directory)/'payload')
  archive.unlink();done+=asset['size'];update(0,total)
 tree.finish();check()
 name=f'cpython-{PYTHON_VERSION}+{PYTHON_BUILD}-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz'
 archive=work/'python.tar.gz'
 manager._download_https('https://github.com/astral-sh/python-build-standalone/releases/download/'+PYTHON_BUILD+'/'+quote(name),archive,timeout=90,max_bytes=assets.PYTHON_ARCHIVE_SIZE,progress=update)
 if archive.stat().st_size!=assets.PYTHON_ARCHIVE_SIZE or digest(archive)!=PYTHON_SHA['x86_64']:raise RuntimeError(tr('Python (Xvfb) téléchargé ne correspond pas à la version attendue', 'The downloaded Python (Xvfb) is not the expected version'))
 check()
 python_stage=work/'python-extract';python_stage.mkdir()
 with archive.open('rb') as stream:
  with tarfile.open(fileobj=MemberSlice(stream,0,archive.stat().st_size,check),mode='r:gz') as tf:
   extract_proton(tf,python_stage,'python',max_files=10000,max_unpacked=256*1024*1024)
 (python_stage/'python').rename(stage/'python');python_stage.rmdir()
 archive.unlink();check()
 if not (stage/'python/bin/python3.13').is_file() or (stage/'python/bin/python3.13').is_symlink():raise RuntimeError(tr('Python Xvfb officiel absent', 'Official Xvfb Python missing'))
 for name,expected in [(assets.LOADER,assets.RECIPE['loader_sha256']),(assets.BINARY,assets.RECIPE['xvfb_sha256'])]:
  path=stage/name
  if path.is_symlink() or digest(path)!=expected:raise RuntimeError(tr('Exécutable Xvfb non conforme', 'Xvfb executable does not match'))
 seal_gl(stage)
 (stage/'bin').mkdir()
 for name in ('Xvfb','python-helper'):
  path=stage/'bin'/name;path.write_text(entry(name));path.chmod(0o755)
 (rootfs/'helpers').mkdir()
 path=rootfs/'helpers/xkbcomp';path.write_text(xkb_helper());path.chmod(0o755)
 for name in ('xkb-relocation.c','xkb-relocation-x86_64.so'):
  destination='xkb-relocation.so' if name.endswith('.so') else name
  shutil.copyfile(assets.DATA/name,rootfs/destination)
 check()
 if progress:progress(total,total)
