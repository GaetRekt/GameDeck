"""Self-contained CPython for helpers/zipapps on immutable or minimal hosts."""
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from urllib.parse import quote
from .runners import find_executable
from .portable_tool_assets import PYTHON_VERSION,PYTHON_BUILD,PYTHON_SHA,host_arch,managed_tool
from .managed_runtime_workspace import Workspace
from .managed_runtime_tree import tool_lease,check_wrapper,digest,run_probe,publish,wrapper_text
from .i18n import tr

class DependencyPythonMixin:
 def _python_status(self):
  error='';first=''
  candidates=dict.fromkeys((find_executable('python3',self.home),shutil.which('python3')))
  for executable in filter(None,candidates):
   if getattr(sys,'frozen',False) and Path(executable).resolve()==Path(sys.executable).resolve():continue
   first=first or str(executable)
   try:
    value=run_probe(self,[executable,'-I','-c','import ssl,ctypes,sqlite3,lzma,bz2,sys;assert sys.version_info>=(3,10);print(sys.version.split()[0])'])
    return {'available':True,'path':str(executable),'version':value,'managed':str(executable)==str(managed_tool(self.home,'python3')),'probe_error':''}
   except (OSError,RuntimeError,subprocess.SubprocessError) as ex:error=error or str(ex)
  return {'available':False,'path':first,'version':'','managed':False,'probe_error':error}

 def ensure_python(self):
  status=self._python_status()
  if status['available']:return {'ok':True,'already':True,**status}
  return self._install_python()

 def _request_python(self):
  status=self._python_status()
  if status['available'] and not status['managed']:return {'ok':True,'already':True,**status}
  return self._install_python()

 def _install_python(self):
  arch=host_arch()
  if not arch:raise RuntimeError(tr('Python portable : architecture Linux non prise en charge', 'Portable Python: Linux architecture not supported'))
  with tool_lease(self,'python'):
   binary=managed_tool(self.home,'python3');check_wrapper(binary,ctx=self.user)
   if binary.is_file():
    try:
     out=run_probe(self,[binary,'-I','-c','import ssl,ctypes,sqlite3,lzma,bz2,sys;print(sys.version.split()[0])'])
     if out==PYTHON_VERSION:return {'ok':True,'already':True,'path':str(binary),'version':out}
    except (RuntimeError,OSError):pass
   name=f'cpython-{PYTHON_VERSION}+{PYTHON_BUILD}-{arch}-unknown-linux-gnu-install_only_stripped.tar.gz'
   url='https://github.com/astral-sh/python-build-standalone/releases/download/'+PYTHON_BUILD+'/'+quote(name)
   with Workspace(self.tools,'.python-runtime-') as workspace:
    work=workspace.path;archive=work/'python.tar.gz';stage=work/'stage';stage.mkdir()
    self._download_https(url,archive,timeout=90,max_bytes=64*1024*1024)
    if digest(archive)!=PYTHON_SHA[arch]:raise RuntimeError(tr('Python téléchargé ne correspond pas à la version attendue', 'The downloaded Python is not the expected version'))
    from .dependency_proton_tar import extract_proton
    with tarfile.open(archive,'r:gz') as tf:extract_proton(tf,stage,'python',max_files=10000,max_unpacked=256*1024*1024)
    workspace.prepare_probe()
    py=stage/'python/bin/python3.13'
    if not py.is_file() or py.is_symlink():raise RuntimeError(tr('Interpréteur Python officiel absent', 'Official Python interpreter missing'))
    version=run_probe(self,[workspace.real/'stage/python/bin/python3.13','-I','-c','import ssl,ctypes,sqlite3,lzma,bz2,venv,sys;print(sys.version.split()[0])'])
    if version!=PYTHON_VERSION:raise RuntimeError(tr('Version Python inattendue', 'Unexpected Python version'))
    workspace.verify()
    root=self.tools/'python-managed'
    return publish(self,stage,'python',PYTHON_VERSION,PYTHON_SHA[arch],'python3',wrapper_text(root,'python/bin/python3.13'))
