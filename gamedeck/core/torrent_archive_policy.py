"""Archive budgets and safe stdlib/7z inspection used by torrent updates."""
from __future__ import annotations

import re
from .archive_link_target import opaque_symbolic_link,validate_opaque_link
import posixpath
import shutil
import stat
import subprocess
import tarfile
import zipfile
from pathlib import Path

from .archive_stream_progress import extract_tar as tracked_tar, extract_zip as tracked_zip, listed
from .safety import is_within;from .i18n import tr;from .extract_room import note_room
from .torrent_shared import (
    MAX_ARCHIVE_ENTRIES, MAX_ARCHIVE_UNPACKED, MAX_ARCHIVE_FILE,
    MAX_ARCHIVE_RATIO, ARCHIVE_RESERVE_BYTES, _friendly_7z_error,
)


def validate_budget(entries,total,largest,compressed,free_bytes=0):
    entries=int(entries or 0); total=int(total or 0); largest=int(largest or 0); compressed=int(compressed or 0); free_bytes=int(free_bytes or 0)
    if entries>MAX_ARCHIVE_ENTRIES: raise RuntimeError(tr(f'Archive refusée : {entries:,} entrées (limite {MAX_ARCHIVE_ENTRIES:,})', f'Archive refused: {entries:,} entries (limit {MAX_ARCHIVE_ENTRIES:,})'))
    if total>MAX_ARCHIVE_UNPACKED: raise RuntimeError(tr(f'Archive refusée : taille extraite > {MAX_ARCHIVE_UNPACKED/1024**3:.0f} Go', f'Archive refused: unpacked size > {MAX_ARCHIVE_UNPACKED/1024**3:.0f} GB'))
    if largest>MAX_ARCHIVE_FILE: raise RuntimeError(tr(f'Archive refusée : un fichier dépasse {MAX_ARCHIVE_FILE/1024**3:.0f} Go', f'Archive refused: a file is larger than {MAX_ARCHIVE_FILE/1024**3:.0f} GB'))
    if compressed>0 and total>8*1024**3 and total/compressed>MAX_ARCHIVE_RATIO: raise RuntimeError(tr('Archive refusée : ratio de compression anormalement élevé', 'Archive refused: abnormally high compression ratio'))
    if free_bytes and total+ARCHIVE_RESERVE_BYTES>free_bytes: raise RuntimeError(tr(f'Espace insuffisant pour extraire : ~{(total+ARCHIVE_RESERVE_BYTES)/1024**3:.1f} Go requis, {free_bytes/1024**3:.1f} Go libres', f'Not enough space to extract: ~{(total+ARCHIVE_RESERVE_BYTES)/1024**3:.1f} GB needed, {free_bytes/1024**3:.1f} GB free'))
    return {'entries':entries,'unpacked_bytes':total,'largest_file':largest,'compressed_bytes':compressed}


def archive_budget(entries,total,largest,compressed,dest,validate):
    try: free=shutil.disk_usage(Path(dest).parent if not Path(dest).exists() else Path(dest)).free
    except OSError: free=0
    note_room(dest,total,free,ARCHIVE_RESERVE_BYTES)
    try:return validate(entries,total,largest,compressed,free)
    except RuntimeError as exc:
        if free and int(total or 0)+ARCHIVE_RESERVE_BYTES>free:  # Waits for the room instead of failing (install_room_wait)
            from .install_room_wait import RoomShort
            raise RoomShort(str(exc),int(total or 0)+ARCHIVE_RESERVE_BYTES,free,dest) from exc
        raise


def check_tree(dest):
    dest=Path(dest).resolve()
    for p in list(dest.rglob('*')):
        try:
            st=p.lstat()
            if stat.S_ISLNK(st.st_mode):
                if not is_within(p.resolve(),dest,allow_equal=True): raise RuntimeError(tr(f'Lien extrait hors destination refusé : {p.relative_to(dest)}', f'Extracted link outside the destination refused: {p.relative_to(dest)}'))
            elif not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
                raise RuntimeError(tr(f'Type de fichier extrait refusé : {p.relative_to(dest)}', f'Extracted file type refused: {p.relative_to(dest)}'))
        except RuntimeError:raise
        except OSError as ex:raise RuntimeError(tr(f'Entrée extraite illisible : {p.name}: {ex}', f'Extracted entry unreadable: {p.name}: {ex}')) from ex


def extract_tar(archive,dest,budget,progress=None):
    from .archive_tar_stream import one_pass, extract as streamed
    if one_pass(archive):return streamed(archive,dest,budget,validate_budget,progress,ARCHIVE_RESERVE_BYTES)  # gz/xz/bz2: read once, not listed then read again
    with tarfile.open(archive) as tf:
        members=listed(tf,progress); files=[m for m in members if m.isfile()]
        budget(len(members),sum(max(0,int(m.size or 0)) for m in files),max([int(m.size or 0) for m in files] or [0]),Path(archive).stat().st_size,dest)
        if hasattr(tarfile,'data_filter'):
            if progress:tracked_tar(tf,dest,members,progress,filter='data')
            else:tf.extractall(dest,filter='data')
            return
        base=Path(dest).resolve(); safe=[]
        for m in members:
            target=(base/m.name).resolve()
            if not (target==base or base in target.parents) or m.issym() or m.islnk() or m.isdev(): raise RuntimeError(tr(f'Entrée d’archive refusée : {m.name}', f'Archive entry refused: {m.name}'))
            safe.append(m)
        if progress:tracked_tar(tf,dest,safe,progress)
        else:tf.extractall(dest,members=safe)


def extract_zip(archive,dest,budget,progress=None):
    base=Path(dest).resolve()
    with zipfile.ZipFile(archive) as zf:
        infos=zf.infolist()
        if any(info.flag_bits & 0x1 for info in infos): raise RuntimeError(tr('Archive ZIP chiffrée : mot de passe non pris en charge en Gaming Mode', 'Encrypted ZIP archive: password not supported in Gaming Mode'))
        files=[i for i in infos if not i.is_dir()]
        budget(len(infos),sum(max(0,int(i.file_size or 0)) for i in files),max([int(i.file_size or 0) for i in files] or [0]),sum(max(0,int(i.compress_size or 0)) for i in files),dest)
        seen=set()
        for info in infos:
            name=info.filename.replace('\\','/');bare=name[:-1] if name.endswith('/') else name;norm=posixpath.normpath(bare);fold=norm.casefold()
            if not bare or norm!=bare or fold in seen:raise RuntimeError(tr(f'Entrée ZIP ambiguë ou dupliquée : {name}', f'Ambiguous or duplicated ZIP entry: {name}'))
            seen.add(fold);target=(base/name).resolve()
            mode=(int(info.external_attr or 0)>>16)&0xffff;kind=stat.S_IFMT(mode)
            if not (target==base or base in target.parents): raise RuntimeError(tr(f'Entrée d’archive refusée : {name}', f'Archive entry refused: {name}'))
            if kind and kind not in {stat.S_IFREG,stat.S_IFDIR}: raise RuntimeError(tr(f'Type d’entrée ZIP refusé : {name}', f'ZIP entry type refused: {name}'))
        if progress:tracked_zip(zf,dest,infos,progress)
        else:zf.extractall(dest)
        for info in infos:
            mode=(info.external_attr>>16)&0o777
            if mode&0o111 and not info.is_dir():
                q=base/info.filename
                try: q.chmod(q.stat().st_mode|stat.S_IXUSR|stat.S_IXGRP|stat.S_IXOTH)
                except OSError: pass

def check_7z_listing(seven,archive,dest=None,runner=None,password='',budget=None):
    password_arg=f'-p{password}' if password else '-p'
    cmd=[seven,'l','-slt','-ba',password_arg,'--',str(archive)]; kwargs=dict(stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,text=True,timeout=600)
    r=(runner(cmd,**kwargs) if runner else subprocess.run(cmd,**kwargs))
    if r.returncode!=0: raise RuntimeError(_friendly_7z_error(r.stdout or '',archive,tr('lecture de l’archive', 'reading the archive')))
    entries=total=largest=packed=0; current={}; opaque_links=[]
    def flush():
        nonlocal entries,total,largest,packed,current
        if not current.get('Path'): current={}; return
        entries+=1
        if str(current.get('Encrypted','')).strip() in {'+','1','true','True'} and not password: raise RuntimeError(tr('Archive chiffrée : mot de passe non pris en charge en Gaming Mode', 'Encrypted archive: password not supported in Gaming Mode'))
        try: size=max(0,int(current.get('Size') or 0))
        except Exception: size=0
        try: ps=max(0,int(current.get('Packed Size') or 0))
        except Exception: ps=0
        total+=size; packed+=ps; largest=max(largest,size)
        if opaque_symbolic_link(current):opaque_links.append(dict(current))
        current={}
    for line in (r.stdout or '').splitlines()+['']:
        if not line.strip(): flush(); continue
        key,sep,val=line.partition(' = ')
        if not sep: continue
        val=val.strip().replace('\\','/')
        if key=='Path' and (val.startswith('/') or re.match(r'^[A-Za-z]:',val) or '..' in val.split('/') or posixpath.normpath(val)!=val): raise RuntimeError(tr(f'Entrée d’archive refusée : {val}', f'Archive entry refused: {val}'))
        if key in {'Symbolic Link','Link','Hard Link'} and val and (val.startswith('/') or re.match(r'^[A-Za-z]:',val) or '..' in val.split('/')): raise RuntimeError(tr(f'Lien d’archive refusé : {val}', f'Archive link refused: {val}'))
        current[key]=val
    if dest is not None and budget: budget(entries,total,largest,packed or Path(archive).stat().st_size,dest)
    for link in opaque_links:validate_opaque_link(seven,archive,link,runner,password)
    return {'entries':entries,'unpacked_bytes':total,'largest_file':largest,'compressed_bytes':packed}
