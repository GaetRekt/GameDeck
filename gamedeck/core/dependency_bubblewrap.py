"""Pinned rootless Bubblewrap; reuse healthy host tools and preserve foreign files."""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from .runners import find_executable
from .portable_tool_assets import host_arch,managed_tool
from .bubblewrap_assets import PACKAGES
from .bubblewrap_runtime import VERSION,probe_bundle,wrapper
from .dependency_deb import extract_package
from .managed_runtime_tree import tool_lease,check_wrapper,digest,run_probe,publish
from .managed_runtime_workspace import Workspace
from .user_io import safe_read_text
from .i18n import tr

class DependencyBubblewrapMixin:
 def _bubblewrap_status(self):
  first='';error=''
  for executable in dict.fromkeys(filter(None,(find_executable('bwrap',self.home),shutil.which('bwrap')))):
   first=first or str(executable)
   try:
    value=run_probe(self,[executable,'--version'])
    if not value.startswith('bubblewrap '):raise RuntimeError('Version Bubblewrap illisible')
    return {'available':True,'path':str(executable),'version':value,'managed':str(executable)==str(managed_tool(self.home,'bwrap')),'probe_error':''}
   except (OSError,RuntimeError,subprocess.SubprocessError) as ex:error=error or str(ex)
  return {'available':False,'path':first,'version':'','managed':False,'probe_error':error}

 def ensure_bubblewrap(self,*,cancelled=None,progress=None):
  if cancelled and cancelled():raise RuntimeError(tr('Installation de dépendance annulée', 'Component install cancelled'))
  status=self._bubblewrap_status()
  if status['available'] and not status.get('managed'):return {'ok':True,'already':True,**status}
  if cancelled is None and progress is None:return self._install_bubblewrap()
  return self._install_bubblewrap(cancelled=cancelled,progress=progress)

 def _install_bubblewrap(self,*,cancelled=None,progress=None):
  def check():
   self._check_running()
   if cancelled and cancelled():raise RuntimeError(tr('Installation de dépendance annulée', 'Component install cancelled'))
  check()
  if host_arch()!='x86_64':raise RuntimeError(tr('Bubblewrap privé : architecture Linux x86_64 requise', 'Private Bubblewrap: Linux x86_64 architecture required'))
  fingerprint=hashlib.sha256(json.dumps(PACKAGES,sort_keys=True).encode()).hexdigest()
  expected=wrapper(self.tools/'bubblewrap-managed',tuple(PACKAGES))
  with tool_lease(self,'bubblewrap',check=check):
   binary=managed_tool(self.home,'bwrap');check_wrapper(binary,ctx=self.user)
   if binary.is_file():
    try:
     receipt=json.loads(safe_read_text(self.tools/'bubblewrap-managed/current/.gamedeck-runtime.json',ctx=self.user,max_bytes=4096))
     valid=receipt=={'tool':'bubblewrap','version':VERSION,'asset_sha256':fingerprint}
     if valid and safe_read_text(binary,ctx=self.user,max_bytes=4096)==expected and run_probe(self,[binary,'--version'])=='bubblewrap '+VERSION:
      return {'ok':True,'already':True,'path':str(binary),'version':VERSION,'managed':True}
    except (RuntimeError,OSError,ValueError,subprocess.SubprocessError):pass
   with Workspace(self.tools,'.bubblewrap-runtime-') as workspace:
    stage=workspace.path/'stage';stage.mkdir()
    total=sum(x['size'] for x in PACKAGES.values());done=0
    for name,asset in PACKAGES.items():
     check();archive=workspace.path/(name+'.deb')
     def update(count,_total):
      check()
      if progress:progress(done+count,total)
     self._download_https(asset['url'],archive,timeout=45,max_bytes=asset['size'],progress=update)
     check();done+=asset['size']
     if archive.stat().st_size!=asset['size'] or digest(archive)!=asset['sha256']:
      raise RuntimeError(tr('Bubblewrap téléchargé ne correspond pas à la version attendue : ', 'The downloaded Bubblewrap is not the expected version: ')+name)
     target=stage/name;target.mkdir()
     extract_package(archive,target,check)
    workspace.prepare_probe()
    probe_bundle(self,workspace.real/'stage',tuple(PACKAGES))
    workspace.verify();check()
    return publish(self,stage,'bubblewrap',VERSION,fingerprint,'bwrap',expected,check=check)
