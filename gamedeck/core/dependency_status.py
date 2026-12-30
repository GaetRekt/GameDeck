import platform
import shutil
import subprocess
from pathlib import Path

from .runners import find_executable
from ..integrations.butlerd import locate_butler
from ..providers.gog import locate_gogdl
from .platform_info import detect_platform
from .redaction import redact_text
from .dependency_vulkan import vulkan_amd_probe
from .seven_zip import asset_for_host
from .portable_tool_assets import host_arch; from .i18n import tr
class DependencyStatusMixin:
    def _seven_zip_probe(self, exe):
        """A 7z binary that merely EXISTS is not necessarily usable. On some
        distros the system 7z fails to load (missing CXXABI/OpenSSL) and would silently break
        every archive extraction. Actually run it and report (works, version_or_error)."""
        if not exe:
            return (False, '')
        try:
            cmd = [str(exe), 'i']
            r = (self.user.run(cmd, capture_output=True, text=True, timeout=2.5) if self.user
                 else subprocess.run(cmd, capture_output=True, text=True, timeout=2.5))
            out = (r.stdout or '').strip()
            if r.returncode == 0 and out:
                return (True, out.splitlines()[0][:160])
            msg = ((r.stderr or '').strip() or out or f'code {r.returncode}')
            return (False, msg.splitlines()[0][:160])
        except Exception as ex:
            return (False, str(ex)[:160])

    def status(self):
        """Return a complete dependency table even when one probe misbehaves.

        This screen is diagnostic UI: a missing optional tool must not blank every
        other row. Expensive network/running-state checks are intentionally avoided.
        """
        errors=[]
        try:q=self.qbit.status(False)
        except Exception as e:q={'binary':'','managed':False,'job':{},'error':redact_text(e)};errors.append('qBittorrent: '+redact_text(e))
        try:a=self.aria.status()
        except Exception as e:a={'available':False,'binary':'','source':'','job':{},'error':redact_text(e)};errors.append('aria2c: '+redact_text(e))
        def safe_find(name):
            try:return self._find_executable(name,self.home)
            except Exception as e:errors.append(f'{name}: {redact_text(e)}');return ''
        umu=safe_find('umu-run');wine=safe_find('wine');flatpak=safe_find('flatpak')
        try:seven=self._seven_zip_status()
        except Exception as e:seven={'available':False,'path':'','version':'','probe_error':redact_text(e),'managed':False}
        bwrap=self._bubblewrap_status();xvfb=self._xvfb_status()
        try:butler=self._locate_butler(self.home)
        except Exception as e:butler='';errors.append('butler: '+redact_text(e))
        try:gogdl=self._locate_gogdl(self.home)
        except Exception as e:gogdl='';errors.append('gogdl: '+redact_text(e))
        try:compat=self.compat.discover()
        except Exception as e:compat=[];errors.append('Proton: '+redact_text(e))
        ge=next((x for x in compat if 'ge-proton' in x['name'].lower() or x['name'].lower().startswith('proton-ge')),None)
        cachy=next((x for x in compat if 'cachy' in str(x.get('name') or '').lower()),None)
        python=self._python_status()
        rows=[
          {'id':'python3','label':tr('Python 3 (helpers et outils gérés)', 'Python 3 (helpers and managed tools)'),**python,'installable':bool(host_arch()),'required_for':tr('UMU, GOGDL et installeurs privés', 'UMU, GOGDL and private installers')},
          {'id':'qbittorrent','label':'qBittorrent','available':bool(q.get('binary')),'version':q.get('version',''),'path':q.get('binary',''),'managed':bool(q.get('managed')),'installable':True,'required_for':'torrent','job':q.get('job') or {},'probe_error':q.get('error','')},
          {'id':'aria2c','label':'aria2c','available':bool(a.get('available')),'version':a.get('version',''),'path':a.get('binary',''),'managed':a.get('source')=='managed','installable':True,'required_for':tr('HTTP optionnel', 'optional HTTP'),'job':a.get('job') or {},'probe_error':a.get('error','')},
          {'id':'7zip','label':'7-Zip',**seven,'installable':bool(asset_for_host()),'requires_system_package':False,'required_for':tr('RAR / 7z / archives multi-parties · installation utilisateur automatique si nécessaire', 'RAR / 7z / multi-part archives · automatic user install if needed')},
          {'id':'bubblewrap','label':'Bubblewrap',**bwrap,'installable':host_arch()=='x86_64','requires_system_package':host_arch()!='x86_64','required_for':tr('isolation des installeurs Windows · outil privé si nécessaire', 'isolation of Windows installers · private tool if needed')},
          {'id':'xvfb','label':tr('Xvfb · affichage privé', 'Xvfb · private display'),**xvfb,'installable':host_arch()=='x86_64','requires_system_package':host_arch()!='x86_64','required_for':tr('installeurs Windows silencieux · runtime privé si nécessaire', 'silent Windows installers · private runtime if needed')},
          {'id':'umu','label':'UMU','available':bool(umu),'version':self._version(umu,('--version',)),'path':str(umu or ''),'managed':bool(umu and str(umu).startswith(str(self.home/'.local'))),'installable':bool(host_arch()),'required_for':tr('jeux Windows', 'Windows games')},
          {'id':'proton-ge','label':'GE-Proton','available':bool(ge),'version':ge.get('name','') if ge else '','path':ge.get('path','') if ge else '','managed':bool(ge and str(ge.get('path','')).startswith(str(self.home))),'installable':True,'required_for':'Proton/UMU'},
          *([{'id':'proton-cachyos','label':'Proton-CachyOS','available':bool(cachy),'version':cachy.get('name','') if cachy else '','path':cachy.get('path','') if cachy else '','managed':False,'installable':False,'requires_system_package':True,'required_for':tr('optionnel CachyOS', 'optional, CachyOS')}] if str(getattr(self,'platform_info',{}).get('family') or '')=='cachyos' else []),
          (lambda v:{'id':'vulkan-amd','label':'Vulkan AMD 64/32 bits (vulkan-radeon + lib32-vulkan-radeon)','available':v[0] and v[1],
                     'version':' + '.join(x for x,ok in (('64 bits',v[0]),('32 bits',v[1])) if ok) or tr('absent', 'missing'),'path':', '.join(v[2]),
                     'managed':False,'installable':False,'requires_system_package':True,'required_for':tr('Proton / DXVK (jeux 32 et 64 bits)', 'Proton / DXVK (32- and 64-bit games)'),
                     'probe_error':'' if v[0] and v[1] else (tr('pilote Vulkan AMD 32 bits absent (lib32)', '32-bit AMD Vulkan driver missing (lib32)') if v[0] else tr('pilote Vulkan AMD absent', 'AMD Vulkan driver missing'))})(vulkan_amd_probe()),
          {'id':'wine','label':'Wine','available':bool(wine),'version':self._version(wine,('--version',)),'path':str(wine or ''),'managed':False,'installable':False,'requires_system_package':True},
          {'id':'flatpak','label':'Flatpak','available':bool(flatpak),'version':self._version(flatpak,('--version',)),'path':str(flatpak or ''),'managed':False,'installable':False,'requires_system_package':True},
          {'id':'butler','label':'itch.io butler','available':bool(butler),'version':self._version(butler,('version',)),'path':str(butler or ''),'managed':bool(butler and str(Path(str(butler)).resolve()).startswith(str(self.tools.resolve()))),'installable':platform.machine().lower() in {'x86_64','amd64'},'required_for':'itch.io'},
          {'id':'gogdl','label':'GOGDL','available':bool(gogdl),'version':self._version(gogdl,('--version',)),'path':str(gogdl or ''),'managed':bool(gogdl and str(gogdl).startswith(str(self.tools))),'installable':bool(host_arch()),'required_for':'GOG'},
        ]
        with self._job_lock: jobs={k:dict(v) for k,v in self._jobs.items()}
        for row in rows:
            # qBittorrent/aria2 own their native background jobs. The other managed
            # dependencies use the generic DependencyManager job below.
            if row['id'] not in {'qbittorrent','aria2c'} and row['id'] in jobs:
                row['job']=jobs[row['id']]
        return {'ok':True,'items':rows,'ready':sum(1 for x in rows if x['available']),'total':len(rows),'errors':errors,'os':dict(getattr(self,'platform_info',{}) or detect_platform())}
    def jobs(self):
        """Cheap job-only status for controller polling.

        Dependency discovery can touch Flatpak/Heroic/compatibility trees and should
        never be executed every second by the operation center.  This endpoint only
        reads in-memory installer state; the full table remains available via
        :meth:`status` for explicit refreshes.
        """
        with self._job_lock:
            generic={k:dict(v) for k,v in self._jobs.items()}
        qjob=(self.qbit.job_state() if hasattr(self.qbit,'job_state') else dict(getattr(self.qbit,'_job',{}) or {}))
        ajob=(self.aria.job_state() if hasattr(self.aria,'job_state') else dict(getattr(self.aria,'_job',{}) or {}))
        jobs={'qbittorrent':qjob,'aria2c':ajob,**generic}
        active={'starting','installing','download','verify','configure','start'}
        return {'ok':True,'jobs':jobs,'active':sum(1 for j in jobs.values() if str((j or {}).get('phase') or '') in active)}
