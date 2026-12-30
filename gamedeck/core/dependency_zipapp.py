"""Verified upstream UMU/GOGDL zipapps, private Python/cache, no git/make/pip."""
import os
import tarfile
import zipfile
from pathlib import Path
from .portable_tool_assets import ZIPAPPS,host_arch,managed_tool
from .managed_runtime_workspace import Workspace
from .managed_runtime_tree import tool_lease,check_wrapper,digest,run_probe,publish,wrapper_text
from .i18n import tr

class DependencyZipappMixin:
 def _install_zipapp(self,kind):
  data=ZIPAPPS[kind];arch=host_arch()
  if not arch:raise RuntimeError(tr('Architecture du runtime non prise en charge', 'Runtime architecture not supported'))
  with tool_lease(self,kind):
   binary=managed_tool(self.home,data['binary']);check_wrapper(binary,ctx=self.user)
   if binary.is_file():
    try:
     value=run_probe(self,[binary,'--version'])
     if data['version'] in value:return {'ok':True,'already':True,'path':str(binary),'version':data['version']}
    except (RuntimeError,OSError):pass
   python=self.ensure_python()
   if not python.get('ok'):return python
   name=(data.get('names') or {}).get(arch) or data['name']
   expected=(data.get('hashes') or {}).get(arch) or data['sha256']
   url=f"https://github.com/{data['repo']}/releases/download/{data['tag']}/{name}"
   with Workspace(self.tools,'.'+kind+'-runtime-') as workspace:
    work=workspace.path;archive=work/'asset';stage=work/'stage';stage.mkdir()
    self._download_https(url,archive,timeout=45,max_bytes=8*1024*1024)
    if digest(archive)!=expected:raise RuntimeError(tr('SHA-256 '+kind+' invalide', 'Invalid '+kind+' SHA-256'))
    pyz=stage/'app.pyz'
    if data.get('member'):
     with tarfile.open(archive,'r:') as tf:
      item=tf.getmember(data['member'])
      if not item.isfile() or item.size>8*1024*1024:raise RuntimeError(tr('Archive zipapp invalide', 'Invalid zipapp archive'))
      pyz.write_bytes(tf.extractfile(item).read())
    else:pyz.write_bytes(archive.read_bytes())
    if not zipfile.is_zipfile(pyz):raise RuntimeError(tr('Application Python officielle invalide', 'Invalid official Python application'))
    with zipfile.ZipFile(pyz) as z:
     if '__main__.py' not in z.namelist():raise RuntimeError(tr('Point d’entrée zipapp absent', 'zipapp entry point missing'))
    # Temporary wrapper uses the same cache isolation as the stable one.
    root=self.tools/(kind+'-managed');text=wrapper_text(root,'',python['path'],self.home,kind)
    temporary=wrapper_text(root,'',python['path'],self.home,kind,current=workspace.real/'stage')
    probe=work/'probe';probe.write_text(temporary);probe.chmod(0o755);workspace.prepare_probe()
    value=run_probe(self,[workspace.real/'probe','--version'])
    workspace.verify()
    if data['version'] not in value:raise RuntimeError(tr('Version officielle '+kind+' inattendue', 'Unexpected official '+kind+' version'))
    return publish(self,stage,kind,data['version'],expected,data['binary'],text)
