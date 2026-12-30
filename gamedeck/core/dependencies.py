import hashlib
import json
import os
import platform
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import zipfile
from pathlib import Path

from .runners import find_executable
from .cancellable_https import RequestScope
from .secure_fetch import fetch_json, fetch_bytes, download_https
from ..integrations.butlerd import locate_butler
from ..providers.gog import locate_gogdl
from .dependency_status import DependencyStatusMixin
from .dependency_install import DependencyInstallMixin
from .i18n import tr


class DependencyManager(DependencyStatusMixin, DependencyInstallMixin):
    def __init__(self, home, settings_dir, compat, qbit_manager, aria2_manager, logs=None, user_context=None, platform_info=None):
        self.home=Path(home);self.settings_dir=Path(settings_dir);self.compat=compat;self.qbit=qbit_manager;self.aria=aria2_manager;self.logs=logs;self.user=user_context;self.platform_info=dict(platform_info or {})
        self.tools=self.home/'.local/share/gamedeck/tools';self.bin=self.home/'.local/bin';self._job_lock=threading.Lock();self._jobs={};self._stop=threading.Event();self._commit_lock=threading.RLock()
        self._download_scope=RequestScope()
        if self.user:self.user.ensure_dir(self.tools)
        else:self.tools.mkdir(parents=True,exist_ok=True)

    def _find_executable(self, *args, **kwargs):
        return find_executable(*args, **kwargs)

    def _locate_butler(self, *args, **kwargs):
        return locate_butler(*args, **kwargs)

    def _locate_gogdl(self, *args, **kwargs):
        return locate_gogdl(*args, **kwargs)

    def _fetch_json(self, *args, **kwargs):
        from .dependency_http import request
        return request(self,fetch_json,'dependency.metadata.http',*args,**kwargs)

    def _check_running(self):
        if self._stop.is_set():raise RuntimeError(tr('Installation de dépendance interrompue par arrêt du Catalogue', 'Component install interrupted: the Catalog is shutting down'))

    def request_shutdown(self):
        self._stop.set();self._download_scope.stop()

    def drain_commits(self):
        with self._commit_lock:pass

    def _download_https(self, *args, **kwargs):
        from .dependency_http import download
        return download(self,download_https,*args,**kwargs)

    def _version(self,exe,args=('--version',)):
        if not exe:return ''
        try:
            cmd=[str(exe),*args];r=(self.user.run(cmd,capture_output=True,text=True,timeout=1.5) if self.user else subprocess.run(cmd,capture_output=True,text=True,timeout=1.5))
            return (r.stdout or r.stderr or '').strip().splitlines()[0][:160]
        except Exception:return ''



    @staticmethod
    def _safe_zip(zf,dest,max_files=20000,max_unpacked=2*1024*1024*1024):
        dest=Path(dest).resolve();infos=zf.infolist()
        if len(infos)>int(max_files):raise RuntimeError(tr('Archive ZIP : trop de fichiers', 'ZIP archive: too many files'))
        total=0;seen=set()
        for i in infos:
            name=i.filename.replace('\\','/');bare=name[:-1] if name.endswith('/') else name;norm=posixpath.normpath(bare);fold=norm.casefold()
            if not bare or norm!=bare or fold in seen:raise RuntimeError(tr('Archive ZIP : chemin ambigu ou dupliqué', 'ZIP archive: ambiguous or duplicate path'))
            seen.add(fold)
            if name.startswith('/') or '..' in Path(name).parts:raise RuntimeError('Archive ZIP dangereuse')
            out=(dest/name).resolve()
            if out!=dest and dest not in out.parents:raise RuntimeError('Archive ZIP hors destination')
            if i.flag_bits & 0x1:raise RuntimeError(tr('Archive ZIP chiffrée non prise en charge', 'Encrypted ZIP archive not supported'))
            mode=(int(i.external_attr or 0)>>16)&0o170000
            if mode and mode not in {0o100000,0o040000}:raise RuntimeError(tr('Type de fichier ZIP refusé', 'ZIP file type refused'))
            if not i.is_dir():
                total+=max(0,int(i.file_size or 0))
                if total>int(max_unpacked):raise RuntimeError(tr('Archive ZIP : taille décompressée excessive', 'ZIP archive: unpacked size too large'))
        zf.extractall(dest)

    @staticmethod
    def _safe_tar(tf,dest,max_files=100000,max_unpacked=16*1024*1024*1024):
        target=Path(dest);dest=target.resolve();members=tf.getmembers()  # extract via `target` (fd-anchored path)
        if len(members)>int(max_files):raise RuntimeError(tr('Archive TAR : trop de fichiers', 'TAR archive: too many files'))
        total=0
        for m in members:
            name=m.name.replace('\\','/')
            if name.startswith('/') or '..' in Path(name).parts:raise RuntimeError('Archive TAR dangereuse')
            out=(dest/name).resolve()
            if out!=dest and dest not in out.parents:raise RuntimeError('Archive TAR hors destination')
            # GameDeck may run as root: dependency archives must never be able to
            # create devices/FIFOs/sockets, even when their path itself is safe.
            if not (m.isfile() or m.isdir()):
                raise RuntimeError(tr(f'Type de fichier TAR refusé : {name}', f'TAR file type refused: {name}'))
            if m.isfile():
                total+=max(0,int(m.size or 0))
                if total>int(max_unpacked):raise RuntimeError(tr('Archive TAR : taille décompressée excessive', 'TAR archive: unpacked size too large'))
        try:
            tf.extractall(target, members=members, filter='data')
        except TypeError:
            # Compatibility with Python/tarfile versions without extraction filters.
            tf.extractall(target, members=members)







