"""Archive/swap primitives for TorrentPipeline.

Callers inject process/filesystem seams so the historical torrent_pipeline monkeypatch
surface remains stable for certification and recovery tests.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tarfile
import time
import uuid
import zipfile
from pathlib import Path

from .torrent_shared import _TAR_SUFFIXES, _friendly_7z_error
from .archive_signature import archive_format
from .process_priority import archive_threads, background_command, lowered
from .torrent_archive_progress import run_7z_progress
from .i18n import tr;from .extract_room import with_room, no_room, noted


def swap_dir(src, final, *, replace):
    src, final = Path(src), Path(final)
    if not final.exists():
        replace(src, final); return
    old = final.with_name(f'.{final.name}.gd-old-{time.time_ns()}-{uuid.uuid4().hex[:8]}')
    replace(final, old)
    try: replace(src, final)
    except BaseException:
        replace(old, final); raise
    shutil.rmtree(old, ignore_errors=True)


def _plain_zip(archive):
    with zipfile.ZipFile(archive) as zf:
        return not any(info.flag_bits & 1 for info in zf.infolist())


def safe_extract(cls, archive, dest, runner=None, password='', progress=None, popen=None, *, which, run, ensure_seven=None):
    archive = Path(archive); dest = Path(dest)
    from .user_context import active
    ctx = active()
    if ctx is not None: ctx.ensure_dir(dest)
    else: dest.mkdir(parents=True, exist_ok=True)
    low = archive.name.lower(); split_zip = False
    signature = archive_format(archive)
    if low.endswith('.zip'):
        stem = archive.stem.casefold()
        try: split_zip = any(re.fullmatch(re.escape(stem)+r'\.z\d{2,3}', x.name.casefold()) for x in archive.parent.iterdir() if x.is_file())
        except OSError: split_zip = False
    if (low.endswith('.zip') or signature == 'zip') and not split_zip and zipfile.is_zipfile(archive) and (not password or _plain_zip(archive)): lowered(cls._extract_zip, archive, dest, **({'progress':progress} if progress else {}))  # unpacked by Python: its own thread, lowered
    elif (low.endswith(_TAR_SUFFIXES) or signature in {'tar','gzip','bzip2','xz','zstd'}) and tarfile.is_tarfile(archive): lowered(cls._extract_tar, archive, dest, **({'progress':progress} if progress else {}))
    else:
        seven = which('7z') or which('7zz') or which('7za')
        if ensure_seven is not None:
            prepared=ensure_seven()
            if not prepared.get('ok') or not prepared.get('path'):
                raise RuntimeError(prepared.get('error') or tr('Préparation automatique 7-Zip impossible', 'Automatic 7-Zip preparation impossible'))
            seven=str(prepared['path'])
        if not seven: raise RuntimeError(tr('Format d’archive nécessitant 7z/7zz ; installer 7-Zip avec les outils de la distribution', 'Archive format needing 7z/7zz; install 7-Zip with your distribution’s tools'))
        cls._check_7z_listing(seven, archive, dest, runner=runner, password=password)
        password_arg=f'-p{password}' if password else '-p'
        # -bsp1 — without it real 7-Zip prints no percentage into a pipe at all.
        cmd=background_command([seven,'x','-y','-snl',*archive_threads(),*(['-bsp1'] if progress and popen else []),password_arg,f'-o{dest}','--',str(archive)])  # Low CPU/I-O priority; 4 threads in game, 2
        if progress and popen:
            rc,out=run_7z_progress(cmd,popen=popen,progress=progress)
        else:
            kwargs=dict(stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,text=True,timeout=6*3600)
            r=(runner(cmd,**kwargs) if runner else run(cmd,**kwargs));rc,out=r.returncode,r.stdout or ''
        if rc != 0:
            msg=with_room(_friendly_7z_error(out, archive, 'extraction'), out, dest)  # The sizes when the disk was full
            low_out=str(out or '').casefold()
            if password and ('wrong password' in low_out or 'encrypted archive' in low_out):
                msg=tr('Le mot de passe automatique de la source a été refusé par 7-Zip · vérifier que tous les volumes sont complets', 'The source’s automatic password was refused by 7-Zip · check that every volume is complete')
            elif no_room(out) and noted(dest)[0]:  # The disk filled during the extraction: the line waits for the room
                from .install_room_wait import RoomShort
                raise RoomShort(msg,*noted(dest),dest,during=True)
            raise RuntimeError(msg)
    cls._check_tree(dest)
    if progress: progress(100.0)  # Fast 7-Zip may only print 0%; completion is now verified.
    return True
