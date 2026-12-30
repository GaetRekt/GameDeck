from pathlib import Path
from .redaction import redact_text
import os
import re
import shutil
from .safety import validate_install_root
from .store import JsonStore
from .installation_presence import EXTERNAL_PREFIXES
from .steam_libraries import steam_library_mounts
from .i18n import tr

_SKIP_FS={"proc","sysfs","tmpfs","devtmpfs","devpts","cgroup","cgroup2","overlay","squashfs","tracefs","debugfs","securityfs","pstore","mqueue","hugetlbfs","configfs","fusectl","efivarfs"}

class StorageService:
    def __init__(self,home,settings,user_context=None):
        self.home=Path(home);self.settings=settings;self.user=user_context
        settings_path=getattr(getattr(settings,'store',None),'path',None)
        self.identity_store=JsonStore(Path(settings_path).with_name('storage-state.json'), {}) if settings_path else None

    def _saved_identity(self):
        if not self.identity_store:return {}
        try:
            row=self.identity_store.load()
            return row if isinstance(row,dict) else {}
        except Exception:return {}

    def remember_configured_root(self,path):
        """Persist technical volume identity outside user-facing Settings.

        Settings.DEFAULT intentionally maps one-to-one to UI controls.  Mount identity is
        runtime bookkeeping, so keeping it in storage-state.json preserves that product
        contract while still letting a removable volume move to another mountpoint.
        """
        raw=str(path or '').strip()
        if not self.identity_store:return self.identity_record(raw) if raw else {}
        ident=self.identity_record(raw) if raw else {}
        if ident.get('device_id'):
            row={'configured_path':raw,'device_id':ident.get('device_id') or '',
                 'relative':ident.get('relative') or '','mount_path':ident.get('mount_path') or ''}
        else:row={}
        self.identity_store.save(row)
        return row
    def _writable(self,path):
        if self.user and self.user.privileged:
            try:return self.user.run(['/usr/bin/test','-w',str(path)],capture_output=True,timeout=3).returncode==0
            except Exception:return False
        return os.access(path,os.W_OK)
    # exFAT/FAT/NTFS: no Unix permissions/symlinks -> Linux binaries lose +x, Proton
    # prefixes and many repacks break. Network FS: slow and unreliable for Proton.
    _FS_WARN={'vfat':'FAT : pas de droits Unix ni de liens, déconseillé pour les jeux',
              'exfat':'exFAT : pas de droits Unix ni de liens (jeux Linux/Proton cassés)',
              'ntfs':'NTFS : droits/liens limités, déconseillé pour Proton','ntfs3':'NTFS : droits/liens limités, déconseillé pour Proton',
              'fuseblk':'NTFS/exFAT (FUSE) : déconseillé pour les jeux',
              'nfs':'Réseau (NFS) : lent pour les jeux','nfs4':'Réseau (NFS) : lent pour les jeux','cifs':'Réseau (SMB) : lent, pas de liens',
              'smb3':'Réseau (SMB) : lent, pas de liens','fuse.sshfs':'Réseau (SSHFS) : lent pour les jeux'}
    _FS_WARN_EN={'vfat':'FAT: no Unix permissions nor links, not advised for games',
             'exfat':'exFAT: no Unix permissions nor links (Linux/Proton games broken)',
             'ntfs':'NTFS: limited permissions/links, not advised for Proton','ntfs3':'NTFS: limited permissions/links, not advised for Proton',
             'fuseblk':'NTFS/exFAT (FUSE): not advised for games',
             'nfs':'Network (NFS): slow for games','nfs4':'Network (NFS): slow for games','cifs':'Network (SMB): slow, no links',
             'smb3':'Network (SMB): slow, no links','fuse.sshfs':'Network (SSHFS): slow for games'}

    @staticmethod
    def _decode_mount_path(value):
        # /proc/mounts escapes spaces/tabs/newlines/backslashes as octal sequences.
        return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), str(value))

    @staticmethod
    def _mount_row(row):
        """Accept the older two-tuples and the source-aware three-tuples."""
        try:
            mount,fs=row[0],row[1];source=row[2] if len(row)>2 else ''
        except Exception:return Path('/'),'', ''
        return Path(mount),str(fs or ''),str(source or '')

    def _mount_table(self):
        rows=[]
        try:
            for line in Path('/proc/mounts').read_text(errors='ignore').splitlines():
                bits=line.split()
                if len(bits)<3 or bits[2] in _SKIP_FS:continue
                m=Path(self._decode_mount_path(bits[1]));source=self._decode_mount_path(bits[0])
                rows.append((m,bits[2],source))
        except OSError:pass
        return rows

    def _mount_for(self,path,table=None):
        p=Path(path).expanduser()
        try:p=p.resolve(strict=False)
        except OSError:pass
        best=None;best_len=-1
        for raw in (table if table is not None else self._mount_table()):
            mount,fs,source=self._mount_row(raw)
            try:
                m=mount.resolve(strict=False);p.relative_to(m)
            except (OSError,ValueError):continue
            if len(str(m))>best_len:best=(m,fs,source);best_len=len(str(m))
        return best

    def _fstype_for(self,path,table=None):
        hit=self._mount_for(path,table);return hit[1] if hit else ''

    @staticmethod
    def _external_mount_root(path):
        parts=Path(str(path or '')).expanduser().parts
        if len(parts)>=5 and parts[:3]==('/', 'run', 'media'):return Path(*parts[:5])
        if len(parts)>=4 and parts[:2]==('/', 'media'):return Path(*parts[:4])
        if len(parts)>=3 and parts[:2]==('/', 'mnt'):return Path(*parts[:3])
        if len(parts)>=4 and parts[:3]==('/', 'var', 'mnt'):return Path(*parts[:4])  # Fedora Atomic: /mnt -> /var/mnt
        return None

    @staticmethod
    def _stable_source_id(source):
        source=str(source or '').strip()
        if source.startswith('UUID='):return 'uuid:'+source[5:]
        if source.startswith('PARTUUID='):return 'partuuid:'+source[9:]
        if '/dev/disk/by-uuid/' in source:return 'uuid:'+Path(source).name
        if '/dev/disk/by-partuuid/' in source:return 'partuuid:'+Path(source).name
        if source.startswith('/dev/'):
            try:
                resolved=Path(source).resolve(strict=True)
                by_uuid=Path('/dev/disk/by-uuid')
                if by_uuid.is_dir():
                    for link in by_uuid.iterdir():
                        try:
                            if link.resolve(strict=True)==resolved:return 'uuid:'+link.name
                        except OSError:continue
            except OSError:pass
            return 'source:'+source
        return 'source:'+source if source and source not in {'none','rootfs'} else ''

    def _device_id(self,path,table=None):
        hit=self._mount_for(path,table)
        if hit:
            mount,_fs,source=hit
            if source and not source.startswith(('overlay','tmpfs')):
                stable=self._stable_source_id(source)
                if stable:return stable
            try:return 'stdev:'+str(os.stat(mount).st_dev)
            except OSError:pass
        p=Path(path).expanduser()
        probe=p if p.exists() else p.parent
        try:return 'stdev:'+str(os.stat(probe).st_dev)
        except OSError:return ''

    def identity_record(self,path):
        """Persistent-ish identity for removable/secondary storage.

        Source device is preferred over mount path; st_dev is the safe fallback within
        a boot.  The relative library path lets a volume reappear at another mountpoint.
        """
        raw=str(path or '').strip()
        if not raw:return {'device_id':'','relative':''}
        p=Path(raw).expanduser();table=self._mount_table()
        hit=self._mount_for(p,table)
        if not hit:return {'device_id':'','relative':''}
        mount,_fs,_source=hit
        # Do not pin the normal internal root filesystem: identity migration is only
        # useful for secondary/removable mount namespaces.
        if not str(mount).startswith(EXTERNAL_PREFIXES):
            return {'device_id':'','relative':''}
        try:relative=str(p.resolve(strict=False).relative_to(mount.resolve(strict=False)))
        except (OSError,ValueError):return {'device_id':'','relative':''}
        return {'device_id':self._device_id(p,table),'relative':relative,'mount_path':str(mount)}

    def _active_external_mount(self,path,table=None):
        table=self._mount_table() if table is None else table
        hit=self._mount_for(path,table)
        if not hit:return None
        mount,_fs,_source=hit
        m=str(mount)
        if m.startswith(EXTERNAL_PREFIXES):
            return hit
        return None

    def external_path_available(self,path):
        """Whether an external-looking path is backed by a real mount right now."""
        p=Path(str(path or '')).expanduser()
        # A legitimate Decky home can itself live below /mnt (tests, custom systems).
        # Paths inside it are user storage, not removable-volume candidates.
        try:
            rp=p.resolve(strict=False);rh=self.home.resolve(strict=False)
            if rp==rh or rh in rp.parents:return True
        except OSError:pass
        if self._external_mount_root(p) is None:return True
        table=self._mount_table();self._mount_table_cache=table
        return bool(self._active_external_mount(p,table))

    def _relocate_saved_device(self,raw,device,relative,table):
        for row in table:
            mount,_fs,_source=self._mount_row(row)
            if not str(mount).startswith(EXTERNAL_PREFIXES):continue
            if self._device_id(mount,table)!=device:continue
            candidate=mount/relative if relative else mount/'Games'
            e=validate_install_root(str(candidate),self.home)
            if not e:
                return {'path':str(candidate),'configured':True,'available':True,'migrated':str(candidate)!=raw,
                        'relocated_from':raw if str(candidate)!=raw else '',
                        'device_id':device,'relative':relative,'mount_path':str(mount)}
        return None

    def resolve_configured_root(self):
        cfg=self.settings.get();raw=str(cfg.get('install_root') or '').strip()
        if not raw:return {'path':str(self.home/'Games'),'configured':False,'available':True,'migrated':False}
        err=validate_install_root(raw,self.home)
        if err:return {'path':raw,'configured':True,'available':False,'migrated':False,'error':err}
        p=Path(raw).expanduser()
        saved=self._saved_identity();saved=saved if str(saved.get('configured_path') or '')==raw else {}
        device=str(saved.get('device_id') or '').strip();relative=str(saved.get('relative') or '').strip()
        external_root=self._external_mount_root(p)

        # External namespaces are special: a stale directory can still exist on the
        # system filesystem after unmount.  Resolve them exclusively from the mount
        # table, even when the configured Games directory itself still exists.
        if external_root is not None:
            table=self._mount_table();self._mount_table_cache=table
            hit=self._active_external_mount(p,table)
            if device:
                if hit and self._device_id(hit[0],table)==device:
                    ident=self.identity_record(p)
                    return {'path':str(p),'configured':True,'available':True,'migrated':False,**ident}
                moved=self._relocate_saved_device(raw,device,relative,table)
                if moved:return moved
                wrong=bool(hit)
                return {'path':raw,'configured':True,'available':False,'migrated':False,'device_id':device,
                        'error':(tr('Un autre volume est monté à cet emplacement : reconnecter le disque du Catalogue', 'Another volume is mounted at this place: reconnect the Catalog drive') if wrong else
                                 tr('Stockage configuré indisponible : reconnecter le disque ou choisir un autre emplacement', 'Configured storage unavailable: reconnect the drive or choose another place'))}
            if not hit:
                return {'path':raw,'configured':True,'available':False,'migrated':False,'legacy_external':True,
                        'error':tr('Stockage externe configuré indisponible : reconnecter le disque ou choisir un autre emplacement', 'Configured external storage unavailable: reconnect the drive or choose another place')}
            # First run on an online legacy mount: it is safe to create the
            # Games child and the caller will persist the stable device identity.
            return {'path':str(p),'configured':True,'available':True,'migrated':False,'legacy_external':True,**self.identity_record(p)}

        # Internal/custom paths are not removable storage. Their historical behaviour
        # is retained: an absent directory can be created by Installer.
        if p.exists():return {'path':str(p),'configured':True,'available':True,'migrated':False,**self.identity_record(p)}
        return {'path':raw,'configured':True,'available':True,'migrated':False,'legacy_untracked':True}

    def _mounts(self):
        out=[];seen_devices=set();table=self._mount_table();self._mount_table_cache=table
        for raw in table:
            m,fs,_source=self._mount_row(raw)
            # GameDeck only suggests removable/secondary storage. Never expose /, /home etc.
            if not str(m).startswith(EXTERNAL_PREFIXES):continue
            if not m.is_dir() or not self._writable(m):continue
            device=self._device_id(m,table)
            if device and device in seen_devices:continue
            if device:seen_devices.add(device)
            target=m/'Games'
            if target not in out:out.append(target)
        # Drives holding a Steam library, wherever they are mounted (CachyOS /data…).
        for m in steam_library_mounts(self.home):
            if self._writable(m) and not validate_install_root(str(m/'Games'),self.home) and m/'Games' not in out:out.append(m/'Games')
        return out

    def roots(self):
        cfg=self.settings.get();default=self.home/'Games';vals=[default]
        custom=str(cfg.get('install_root') or '').strip();resolved=self.resolve_configured_root() if custom else None
        effective=str((resolved or {}).get('path') or custom).strip()
        err=validate_install_root(effective,self.home) if effective else ''
        if not err:
            if effective:vals.insert(0,Path(effective).expanduser())
            for x in self._mounts():
                if all(str(x)!=str(v) for v in vals):vals.append(x)
        rows=self._stats(vals,effective)
        if resolved and resolved.get('migrated'):
            for row in rows:
                if row.get('path')==effective:
                    row['selected']=True;row['relocated_from']=resolved.get('relocated_from');row['migrated']=True
                    row['notice']=tr('Disque reconnu malgré un nouveau point de montage', 'Drive recognised despite a new mount point')
        if resolved and not resolved.get('available'):
            rows.insert(0,{'path':custom,'label':tr('Dossier configuré', 'Configured folder'),'error':resolved.get('error') or tr('Stockage indisponible', 'Storage unavailable'),'selected':True,'source':'custom','device_id':resolved.get('device_id','')})
        elif err:
            rows.insert(0,{'path':effective,'label':tr('Dossier configuré', 'Configured folder'),'error':err,'selected':False,'source':'custom'})
        # Prefer a writable target with the most free space, but never silently change selection.
        valid=[x for x in rows if not x.get('error') and not x.get('warning')] or [x for x in rows if not x.get('error')]
        if valid:
            best=max(valid,key=lambda x:int(x.get('free') or 0)).get('path')
            for x in rows:x['recommended']=x.get('path')==best
        return rows

    def _stats(self,vals,custom):
        out=[];seen=set();table=getattr(self,'_mount_table_cache',None) or self._mount_table();self._mount_table_cache=table
        for raw in vals:
            p=Path(raw).expanduser()
            try:key=str(p.resolve(strict=False))
            except OSError:key=str(p)
            if key in seen:continue
            seen.add(key)
            source='default' if p==self.home/'Games' else ('custom' if custom and str(p)==custom else 'mount')
            try:
                # The internal default is GameDeck-owned and safe to initialise. Mount
                # candidates are only probed; listing storage must never create folders
                # on removable/network media.
                if source=='default' and not p.exists():
                    if self.user:self.user.ensure_dir(p)
                    else:p.mkdir(parents=True,exist_ok=True)
                probe=p if p.exists() else p.parent
                if not probe.exists():raise OSError('Parent storage path does not exist')
                u=shutil.disk_usage(probe)
                label=tr('Stockage interne', 'Internal storage') if source=='default' else (p.parent.name or str(p.parent))   # a drive's name, as the player knows it
                fs=getattr(self,'_fstypes',{}).get(str(p),'') or self._fstype_for(p,table)
                hit=self._mount_for(p,table);mount_path=str(hit[0]) if hit else '';mount_source=hit[2] if hit else ''
                row={'path':str(p),'label':label,'total':u.total,'free':u.free,'used':u.used,'selected':str(p)==custom if custom else p==self.home/'Games','source':source,'fstype':fs,
                     'device_id':self._device_id(p,table),'mount_path':mount_path,'mount_source':mount_source}
                if fs in self._FS_WARN:row['warning']=tr(self._FS_WARN[fs], self._FS_WARN_EN[fs])
                out.append(row)
            except Exception as e:out.append({'path':str(p),'label':str(p),'error':redact_text(e),'selected':False,'source':source})
        return out
