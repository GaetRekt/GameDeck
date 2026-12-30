"""Verified GE-Proton installation without replacing host/user compatibility tools."""
import hashlib
import platform
import re
import tarfile
from .managed_runtime_tree import tool_lease
from .managed_runtime_workspace import Workspace
from .dependency_proton_publish import existing_proton,publish_proton,owned
from .dependency_proton_tar import extract_proton
from .dependency_proton_release import release as ge_release,archive_asset,pinned,MEASURED_UMU
from .i18n import tr

class _CheckedArchive:
    """Check shutdown on every compressed input block, including TAR header scans."""
    def __init__(self,source,check):self.source,self.check=source,check
    def read(self,*args):self.check();return self.source.read(*args)
    def __getattr__(self,name):return getattr(self.source,name)

class DependencyProtonMixin:
    def _install_proton_ge(self,generation=0,measured=False):
        if platform.system()!='Linux':return {'ok':False,'error':'GE-Proton requiert Linux'}
        with tool_lease(self,'proton-ge'):
            return self._install_proton_ge_locked(generation,measured)

    def _install_proton_ge_locked(self,generation=0,measured=False):
        arch=platform.machine().lower()
        suffix='-aarch64' if arch in {'aarch64','arm64'} else '-x86_64' if arch in {'x86_64','amd64'} else ''
        if not suffix:return {'ok':False,'error':tr(f'Architecture GE-Proton non supportée : {arch}', f'Unsupported GE-Proton architecture: {arch}')}
        doc=pinned(self._fetch_json,*MEASURED_UMU) if measured else ge_release(self._fetch_json,generation)   # the build measured to start a game's fix; else the latest GE-Proton, or the newest of a generation
        self._check_running()
        if measured and not doc:return {'ok':False,'error':tr(f'Publication {MEASURED_UMU[1]} introuvable', f'Version {MEASURED_UMU[1]} not found')}
        if generation and not doc:return {'ok':False,'error':tr(f'Aucune publication GE-Proton {int(generation)} trouvée', f'No GE-Proton {int(generation)} version found')}
        assets=doc.get('assets') or []
        asset=archive_asset(assets,suffix,MEASURED_UMU[1] if measured else '')
        if not asset:return {'ok':False,'error':tr('Asset GE-Proton compatible introuvable', 'No compatible GE-Proton asset found')}
        name=str(asset['name']);release=name[:-7]
        if not re.fullmatch(r'(?:GE-Proton|UMU-Proton-)[0-9][A-Za-z0-9._+-]{0,120}',release):raise RuntimeError(tr('Nom d’asset GE-Proton invalide', 'Invalid GE-Proton asset name'))
        checksum=next((x for x in assets if str(x.get('name') or '')==release+'.sha512sum'),None)
        if not checksum:return {'ok':False,'error':tr('Checksum SHA-512 GE-Proton introuvable', 'GE-Proton SHA-512 checksum not found')}
        bases=[self.home/'.steam/root',self.home/'.local/share/Steam',self.home/'.steam/steam']
        root=next((x for x in bases if x.exists()),bases[0])/'compatibilitytools.d'
        if self.user:self.user.ensure_dir(root)
        else:root.mkdir(parents=True,exist_ok=True)
        present=existing_proton(root,release)
        if present:return owned(self,root,release,present)
        # Staging stays FD-anchored on the destination filesystem, never a tmpfs
        # sized independently of the actual Steam disk.
        with Workspace(root,'.gamedeck-proton-') as workspace:
            work=workspace.path;archive=work/'archive.tar.gz';sumfile=work/'checksum';stage=work/'extract';stage.mkdir()
            self._download_https(str(asset['browser_download_url']),archive,headers={'User-Agent':'GameDeck/2.2'},timeout=120,max_bytes=4*1024**3)
            self._download_https(str(checksum['browser_download_url']),sumfile,headers={'User-Agent':'GameDeck/2.2'},timeout=30,max_bytes=1024*1024)
            self._check_running();workspace.verify()
            matches=[m.group(1).lower() for line in sumfile.read_text(encoding='utf-8',errors='replace').splitlines()
                if (m:=re.fullmatch(r'([0-9a-fA-F]{128})\s+\*?'+re.escape(name),line.strip()))]
            if len(matches)!=1:raise RuntimeError(tr('Checksum SHA-512 GE-Proton illisible ou ambigu', 'GE-Proton SHA-512 checksum unreadable or ambiguous'))
            digest=hashlib.sha512()
            with archive.open('rb') as handle:
                for chunk in iter(lambda:handle.read(4*1024*1024),b''):
                    self._check_running();digest.update(chunk)
            if digest.hexdigest()!=matches[0]:raise RuntimeError(tr('SHA-512 GE-Proton invalide', 'Invalid GE-Proton SHA-512'))
            with archive.open('rb') as raw,tarfile.open(fileobj=_CheckedArchive(raw,self._check_running),mode='r:gz') as tf:
                extract_proton(tf,stage,release)
            self._check_running()
            return owned(self,root,release,publish_proton(self,workspace,stage,root,release,matches[0],'proton-umu' if measured else 'proton-ge'))
