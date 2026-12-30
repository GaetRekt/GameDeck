"""Verified, atomic 7-Zip installation in the Decky user's tool directory."""
import hashlib
import os
import tarfile
import tempfile
from pathlib import Path

from .operation_lock import OperationLock
from .seven_zip import VERSION, asset_for_host, managed_binary, managed_path
from .user_io import safe_copy_file
from .i18n import tr

class DependencySevenZipMixin:
    def _seven_zip_status(self):
        paths=[managed_binary(self.home)]
        paths.extend(self._find_executable(name,self.home) for name in ('7z','7zz','7za'))
        first_error='';first_path='';seen=set()
        for path in paths:
            if not path or str(path) in seen:continue
            seen.add(str(path));ok,version=self._seven_zip_probe(path)
            if ok:return {'available':True,'path':str(path),'version':version,'probe_error':'','managed':str(path)==str(managed_path(self.home))}
            if not first_error:first_error,first_path=version,str(path)
        return {'available':False,'path':first_path,'version':'','probe_error':first_error,'managed':False}

    def ensure_seven_zip(self):
        """Called only when a confirmed archive actually needs the external engine."""
        status=self._seven_zip_status()
        if status['available']:return {'ok':True,'already':True,**status}
        return self._install_seven_zip()

    def _install_seven_zip(self):
        asset=asset_for_host()
        if not asset:return {'ok':False,'error':tr('7-Zip géré : architecture Linux non prise en charge', 'Managed 7-Zip: Linux architecture not supported')}
        if os.geteuid()==0 and (not self.user or self.user.uid==0):
            return {'ok':False,'error':tr('Utilisateur Decky requis pour installer et vérifier 7-Zip', 'Decky user required to install and check 7-Zip')}
        lease=OperationLock.try_acquire(self.tools/'.7zip-install.lock',metadata='dependency=7zip')
        if lease is None:return {'ok':False,'busy':True,'error':tr('Installation 7-Zip déjà en cours ; réessayer une fois terminée', '7-Zip install already under way; try again once it ends')}
        try:
            dst=managed_path(self.home)
            existing=managed_binary(self.home)
            ok,version=self._seven_zip_probe(existing)
            if ok and VERSION in version:return {'ok':True,'already':True,'path':existing,'version':version}
            name,digest=asset
            with tempfile.TemporaryDirectory(prefix='gamedeck-7zip-') as temp:
                work=Path(temp);archive=work/name;stage=work/'extract'
                self._download_https(f'https://github.com/ip7z/7zip/releases/download/{VERSION}/{name}',archive,
                                     timeout=30,max_bytes=8*1024*1024,headers={'User-Agent':'GameDeck/2.2'})
                if hashlib.sha256(archive.read_bytes()).hexdigest()!=digest:
                    raise RuntimeError(tr('7-Zip téléchargé ne correspond pas à la version attendue', 'The downloaded 7-Zip is not the expected version'))
                with tarfile.open(archive,'r:xz') as tf:self._safe_tar(tf,stage,max_files=100,max_unpacked=32*1024*1024)
                candidate=stage/'7zz'
                if not candidate.is_file() or candidate.is_symlink():raise RuntimeError(tr('Binaire officiel 7zz absent', 'Official 7zz binary missing'))
                candidate.chmod(0o755)
                # Verified files contain no secrets. Allow the unprivileged probe
                # to traverse root-owned staging, without granting it write access.
                work.chmod(0o755);stage.chmod(0o755)
                ok,version=self._seven_zip_probe(candidate)
                if not ok or VERSION not in version:raise RuntimeError(tr('7-Zip officiel ne démarre pas : ', 'Official 7-Zip does not start: ')+version)
                if self.user:self.user.ensure_dir(dst.parent)
                else:dst.parent.mkdir(parents=True,exist_ok=True)
                if dst.is_symlink():raise RuntimeError(tr('Destination 7-Zip liée refusée', 'Linked 7-Zip destination refused'))
                safe_copy_file(candidate,dst,0o755,ctx=self.user)
                return {'ok':True,'path':str(dst),'version':version,'managed':True}
        finally:lease.release()
