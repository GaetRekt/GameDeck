"""Acquire Xvfb only on demand; never invoke an OS package manager."""
import json
import shutil
import subprocess
from pathlib import Path
from .runners import find_executable
from .portable_tool_assets import host_arch,managed_tool
from .managed_runtime_tree import tool_lease,check_wrapper,run_probe,publish,digest
from .managed_runtime_workspace import Workspace
from .user_io import safe_read_text
from . import xvfb_assets as assets
from . import xvfb_runtime as runtime
from .xvfb_probe import probe
from .xvfb_acquire import assemble
from .i18n import tr

class DependencyXvfbMixin:
 def _xvfb_status(self):
  first='';error=''
  for path in dict.fromkeys(filter(None,(find_executable('Xvfb',self.home),shutil.which('Xvfb')))):
   first=first or str(path)
   try:
    value=run_probe(self,[path,'-help'])
    if '-displayfd' not in value:raise RuntimeError(tr('Xvfb sans allocation privée de display', 'Xvfb without a private display allocation'))
    return {'available':True,'path':str(path),'managed':str(path)==str(managed_tool(self.home,'Xvfb')),'version':'','probe_error':''}
   except (OSError,RuntimeError,subprocess.SubprocessError) as ex:error=error or str(ex)
  return {'available':False,'path':first,'managed':False,'version':'','probe_error':error}

 def ensure_private_display(self,*,cancelled=None,progress=None):
  def check():
   self._check_running()
   if cancelled and cancelled():raise RuntimeError(tr('Installation de dépendance annulée', 'Component install cancelled'))
  check();status=self._xvfb_status()
  if status['available'] and not status['managed']:
   python=self.ensure_python();check()
   plan={**status,'python':python['path']}
   bwrap=self.ensure_bubblewrap(cancelled=cancelled,progress=None)['path']
   try:
    probe(self,plan,bwrap);check()
    return {'ok':True,'already':True,**plan}
   except (RuntimeError,OSError,subprocess.SubprocessError):check()
  return self._install_xvfb(cancelled=cancelled,progress=progress)

 def _install_xvfb(self,*,cancelled=None,progress=None):
  def check():
   self._check_running()
   if cancelled and cancelled():raise RuntimeError(tr('Installation de dépendance annulée', 'Component install cancelled'))
  check()
  if host_arch()!='x86_64':raise RuntimeError(tr('Xvfb privé : architecture Linux x86_64 requise', 'Private Xvfb: Linux x86_64 architecture required'))
  assets.validate();fingerprint=assets.fingerprint();root=self.tools/'xvfb-managed';expected=runtime.wrapper(root)
  bwrap=self.ensure_bubblewrap(cancelled=cancelled,progress=None)['path']
  with tool_lease(self,'xvfb',check=check):
   binary=managed_tool(self.home,'Xvfb');check_wrapper(binary,ctx=self.user)
   if binary.is_file():
    try:
     current=(root/'current').resolve(strict=True)
     if current.parent!=root/'versions':raise RuntimeError('Runtime Xvfb hors versions')
     receipt=json.loads(safe_read_text(current/'.gamedeck-runtime.json',ctx=self.user,max_bytes=4096))
     valid=receipt=={'tool':'xvfb','version':assets.VERSION,'asset_sha256':fingerprint}
     valid=valid and safe_read_text(binary,ctx=self.user,max_bytes=4096)==expected
     valid=valid and all(safe_read_text(current/'bin'/name,ctx=self.user,max_bytes=4096)==runtime.entry(name) for name in ('Xvfb','python-helper'))
     valid=valid and all(not (current/name).is_symlink() and digest(current/name)==assets.RECIPE[key] for name,key in ((assets.LOADER,'loader_sha256'),(assets.BINARY,'xvfb_sha256'),('rootfs/xkb-relocation.so','helper_sha256')))
     if valid:
      probe(self,runtime.paths(current),bwrap);check()
      return {'ok':True,'already':True,'managed':True,'version':assets.VERSION,**runtime.paths(current)}
    except (RuntimeError,OSError,ValueError,subprocess.SubprocessError):pass
   with Workspace(self.tools,'.xvfb-runtime-') as workspace:
    stage=workspace.path/'stage';stage.mkdir()
    assemble(self,workspace.path,stage,check,progress)
    workspace.prepare_probe();probe(self,runtime.paths(workspace.real/'stage'),bwrap)
    workspace.verify();check()
    publish(self,stage,'xvfb',assets.VERSION,fingerprint,'Xvfb',expected,check=check)
    return {'ok':True,'managed':True,'version':assets.VERSION,**runtime.paths((root/'current').resolve(strict=True))}
