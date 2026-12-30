"""One-file GameDeck state backup / restore.

Backups deliberately contain configuration/state, not installed games or active transfer
payloads.  API keys are included so a restore is actually complete; files are therefore
created mode 0600 and the UI warns the user to keep them private.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from .atomic_io import atomic_copy_file
from .redaction import redact_text
from .state_backup_cache import CACHE_POLICY, reproducible_cache
from .i18n import tr

SCHEMA = 1
MAX_FILES = 5000
MAX_TOTAL = 512 * 1024 * 1024
MAX_MANIFEST = 4 * 1024 * 1024
VOLATILE = {
    'downloads.json', 'torrent-jobs.json', 'catalog-jobs.json', 'move-journal.json',
    'play-paused-torrents.json', 'provider-health.json',
    # The SQLite catalogue index is a rebuildable cache keyed to catalog.json's
    # inode/mtime/size. Backing it up wastes tens of MiB and restoring it can only
    # produce a stale cache that will be ignored and rebuilt anyway.
    'catalog.json.index.sqlite',
}
EXCLUDE_DIRS = {'provider-packages', 'install-traces', '__pycache__', '.pytest_cache'}
# Files that anchor what the (root) backend trusts and executes.
TRUST_FILES = {'plugin-update.json', 'provider-registry.json', 'provider-packages-state.json'}


class StateBackup:
    def __init__(self, home, settings_dir, logs=None, user_context=None):
        self.home = Path(home)
        self.settings_dir = Path(settings_dir)
        self.logs = logs
        self.user = user_context
        self.root = self.home / 'Games/GameDeck/Backups'
        if self.user:
            self.user.ensure_dir(self.root, 0o700)
        else:
            self.root.mkdir(parents=True, exist_ok=True)
            try: os.chmod(self.root, 0o700)
            except OSError: pass

    def _log(self, level, msg):
        if self.logs:
            self.logs.add(level, msg)

    @staticmethod
    def _emit(progress_cb, **patch):
        """Best-effort progress callback.

        Backup/restore is authoritative; a UI/telemetry callback must never make the
        operation fail.  Keep payloads path-free so the shared maintenance snapshot
        stays safe to expose through diagnostics and the operation centre.
        """
        if not progress_cb:
            return
        try:
            progress_cb(**patch)
        except Exception:
            pass

    @staticmethod
    def _sha(path):
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                h.update(chunk)
        return h.hexdigest()


    @staticmethod
    def _archive_file(zf, path, arcname):
        """Archive one verified descriptor; digest and ZIP content are the same bytes."""
        flags=os.O_RDONLY|getattr(os,'O_CLOEXEC',0)|getattr(os,'O_NOFOLLOW',0)
        fd=os.open(str(path),flags)
        try:
            st=os.fstat(fd)
            import stat as _stat
            if not _stat.S_ISREG(st.st_mode):raise PermissionError(tr(f'Fichier non régulier refusé : {path}', f'Non-regular file refused: {path}'))
            h=hashlib.sha256();written=0
            with os.fdopen(fd,'rb') as src, zf.open(arcname,'w') as out:
                fd=None
                while True:
                    chunk=src.read(1024*1024)
                    if not chunk:break
                    written+=len(chunk)
                    if written>MAX_TOTAL:raise ValueError(tr('Fichier de sauvegarde anormalement volumineux', 'Backup file abnormally large'))
                    h.update(chunk);out.write(chunk)
            return written,h.hexdigest()
        finally:
            if fd is not None:os.close(fd)

    def _files(self):
        rows = []
        validated = {}
        if not self.settings_dir.is_dir():
            return rows
        for p in sorted(self.settings_dir.rglob('*')):
            try:
                rel = p.relative_to(self.settings_dir)
            except ValueError:
                continue
            if any(part in EXCLUDE_DIRS for part in rel.parts):
                continue
            if rel.name in VOLATILE:
                continue
            if reproducible_cache(self.settings_dir, rel, validated):
                continue
            try:
                if p.is_symlink() or not p.is_file():
                    continue
                st = p.stat()
            except OSError:
                continue
            rows.append((p, rel.as_posix(), int(st.st_size)))
        return rows

    def create(self, version='', progress=None):
        self._emit(progress, phase='inventory', current=tr('Inventaire de la configuration', 'Listing the configuration'), progress=2, done=0, total=0, detail='')
        try:
            files = self._files()
            total = sum(x[2] for x in files)
        except Exception as e:
            return {'ok': False, 'error': redact_text(e)}
        if len(files) > MAX_FILES or total > MAX_TOTAL:
            return {'ok': False, 'error': tr(f'Sauvegarde trop volumineuse ({len(files)} fichiers, {total} octets)', f'Backup too large ({len(files)} files, {total} bytes)')}
        self._emit(progress, phase='inventory', current=tr(f'{len(files)} fichier(s) à sauvegarder', f'{len(files)} file(s) to back up'), progress=8, done=0, total=len(files), detail=tr(f'{total} octets à archiver', f'{total} bytes to archive'))
        # A restore creates a safety backup immediately before reading the selected
        # archive. Second-resolution names could overwrite a backup created moments
        # earlier (including the source being restored). time_ns makes collisions
        # practically impossible and keeps the operation non-destructive.
        stamp = time.strftime('%Y%m%d-%H%M%S') + f'-{time.time_ns() % 1_000_000_000:09d}'
        final = self.root / f'GameDeck-state-{stamp}.zip'
        fd, tmp_name = tempfile.mkstemp(prefix='gamedeck-state-', suffix='.zip')
        os.close(fd)
        tmp = Path(tmp_name)
        try:
            manifest = {
                'schema': SCHEMA, 'created_at': int(time.time()), 'version': str(version or ''),
                'contains_secrets': True, 'settings_dir_name': self.settings_dir.name,
                'excluded_volatile': sorted(VOLATILE), 'files': [],
                'cache_policy': CACHE_POLICY,
            }
            with zipfile.ZipFile(tmp, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
                actual_total=0
                step=max(1,len(files)//100) if files else 1
                for index,(path, rel, _size) in enumerate(files,1):
                    size,digest=self._archive_file(zf,path,'settings/'+rel);actual_total+=size
                    if actual_total>MAX_TOTAL:raise ValueError(tr('Sauvegarde trop volumineuse pendant la lecture', 'Backup too large while reading'))
                    manifest['files'].append({'path': rel, 'size': size, 'sha256': digest})
                    if index==1 or index==len(files) or index%step==0:
                        pct=10+int(78*index/max(1,len(files)))
                        self._emit(progress, phase='archive', current=tr(f'Archivage {index}/{len(files)}', f'Archiving {index}/{len(files)}'), progress=pct, done=index, total=len(files), detail=tr(f'{actual_total}/{total} octets lus', f'{actual_total}/{total} bytes read'))
                self._emit(progress, phase='manifest', current=tr('Écriture du manifeste', 'Writing the manifest'), progress=92, done=len(files), total=len(files), detail=tr(f'{actual_total} octets archivés', f'{actual_total} bytes archived'))
                zf.writestr('MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8', 'backslashreplace'))
                zf.writestr('README.txt',
                    'GameDeck state backup. Contains configuration and API secrets. Keep this file private.\n'
                    'Installed games and active download payloads are intentionally not included.\n' + CACHE_POLICY + '\n')
            self._emit(progress, phase='commit', current=tr('Finalisation de la sauvegarde', 'Finishing the backup'), progress=97, done=len(files), total=len(files), detail=tr('Copie atomique du ZIP', 'Atomic copy of the ZIP'))
            if self.user:
                self.user.copy_file(tmp, final, 0o600)
            else:
                atomic_copy_file(tmp, final, 0o600)
            self._log('info', f'backup GameDeck créé : {final}')
            self._emit(progress, phase='done', current=tr('Sauvegarde terminée', 'Backup finished'), progress=100, done=len(files), total=len(files), detail=tr(f'{actual_total} octets sauvegardés', f'{actual_total} bytes backed up'))
            return {'ok': True, 'path': str(final), 'files': len(files), 'bytes': actual_total, 'contains_secrets': True}
        except Exception as e:
            return {'ok': False, 'error': redact_text(e)}
        finally:
            try: tmp.unlink(missing_ok=True)
            except OSError: pass

    def list(self, limit=20):
        out=[]
        try:
            rows=sorted((p for p in self.root.glob('GameDeck-state-*.zip') if p.is_file()), key=lambda p:p.stat().st_mtime, reverse=True)
        except OSError:
            rows=[]
        for p in rows[:max(1,min(int(limit or 20),100))]:
            try: st=p.stat()
            except OSError: continue
            out.append({'path':str(p),'name':p.name,'size':int(st.st_size),'mtime':int(st.st_mtime)})
        return {'ok':True,'items':out,'root':str(self.root)}

    @staticmethod
    def _safe_member(name):
        p=Path(str(name).replace('\\','/'))
        return bool(name) and not p.is_absolute() and '..' not in p.parts

    def restore(self, backup_path, version='', progress=None):
        src=Path(str(backup_path or '')).expanduser()
        if self.user:
            err=self.user.file_error(src)
            if err:return {'ok':False,'error':err}
        if not src.is_file():return {'ok':False,'error':tr('Fichier de sauvegarde introuvable', 'Backup file not found')}
        self._emit(progress, phase='safety-backup', current=tr('Sauvegarde de sécurité avant restauration', 'Safety backup before restoring'), progress=3, done=0, total=0, detail=tr('Protection de l’état actuel', 'Protecting the current state'))
        pre=self.create(version)
        if not pre.get('ok'):
            return {'ok':False,'error':tr('Impossible de créer la sauvegarde de sécurité avant restauration : ', 'Cannot create the safety backup before restoring: ')+str(pre.get('error') or '')}
        self._emit(progress, phase='verify', current=tr('Vérification de l’archive', 'Checking the archive'), progress=14, done=0, total=0, detail=tr('Structure, manifeste et limites', 'Structure, manifest and limits'))
        stage=Path(tempfile.mkdtemp(prefix='gamedeck-restore-'))
        try:
            if self.user: archive_fh=self.user.open_read_binary(src)
            else:
                from .user_io import safe_open_read_binary
                archive_fh=safe_open_read_binary(src)
            with archive_fh, zipfile.ZipFile(archive_fh,'r') as zf:
                infos=zf.infolist()
                if len(infos)>MAX_FILES+10:return {'ok':False,'error':tr('Archive de sauvegarde contient trop de fichiers', 'Backup archive holds too many files')}
                total=sum(max(0,int(i.file_size)) for i in infos)
                if total>MAX_TOTAL:return {'ok':False,'error':tr('Archive de sauvegarde trop volumineuse', 'Backup archive too large')}
                try:
                    manifest_info=zf.getinfo('MANIFEST.json')
                    if int(manifest_info.file_size or 0)>MAX_MANIFEST:
                        return {'ok':False,'error':tr('Sauvegarde du Catalogue trop grande', 'Catalog backup too large')}
                    manifest=json.loads(zf.read(manifest_info).decode('utf-8'))
                except Exception:return {'ok':False,'error':tr('Sauvegarde du Catalogue illisible ou incomplète', 'Catalog backup unreadable or incomplete')}
                if not isinstance(manifest,dict) or int(manifest.get('schema') or 0)!=SCHEMA:
                    return {'ok':False,'error':tr('Version de sauvegarde du Catalogue non prise en charge', 'Catalog backup version not supported')}
                declared=[x for x in manifest.get('files') or [] if isinstance(x,dict) and x.get('path')]
                expected={str(x.get('path')):x for x in declared}
                if len(expected)!=len(declared) or any(not self._safe_member(rel) for rel in expected):
                    return {'ok':False,'error':tr('Manifeste contient des chemins dupliqués ou dangereux', 'Manifest holds duplicated or unsafe paths')}
                seen=set()
                extract_total=len(expected);extract_done=0;extract_step=max(1,extract_total//100) if extract_total else 1
                self._emit(progress, phase='extract', current=f'Extraction 0/{extract_total}', progress=24, done=0, total=extract_total, detail=tr(f'{total} octets déclarés', f'{total} bytes declared'))
                for info in infos:
                    name=str(info.filename or '')
                    if name in {'MANIFEST.json','README.txt'}:continue
                    if not name.startswith('settings/') or not self._safe_member(name):
                        return {'ok':False,'error':tr('Chemin dangereux dans la sauvegarde', 'Unsafe path in the backup')}
                    rel=name[len('settings/'):]
                    if rel in seen:return {'ok':False,'error':tr(f'Fichier dupliqué dans la sauvegarde : {rel}', f'Duplicated file in the backup: {rel}')}
                    seen.add(rel)
                    if rel not in expected:return {'ok':False,'error':tr(f'Fichier non déclaré dans le manifeste : {rel}', f'File not declared in the manifest: {rel}')}
                    # The backend can run as root: ZIP metadata must not describe
                    # symlinks, FIFOs, sockets or device nodes. Only files/dirs are valid.
                    mode=(int(info.external_attr or 0)>>16)&0o170000
                    if mode and mode not in {0o100000,0o040000}:
                        return {'ok':False,'error':tr('Type de fichier ZIP refusé dans la sauvegarde', 'ZIP file type refused in the backup')}
                    target=stage/rel;target.parent.mkdir(parents=True,exist_ok=True)
                    with zf.open(info,'r') as inp, open(target,'wb') as out:shutil.copyfileobj(inp,out,1024*1024)
                    actual_size=target.stat().st_size;declared_size=int(expected[rel].get('size') or 0)
                    if declared_size!=actual_size:return {'ok':False,'error':tr(f'Taille invalide : {rel}', f'Invalid size: {rel}')}
                    got=self._sha(target);want=str(expected[rel].get('sha256') or '')
                    if want and got.lower()!=want.lower():return {'ok':False,'error':tr(f'Checksum invalide : {rel}', f'Invalid checksum: {rel}')}
                    extract_done+=1
                    if extract_done==1 or extract_done==extract_total or extract_done%extract_step==0:
                        pct=24+int(36*extract_done/max(1,extract_total))
                        self._emit(progress, phase='extract', current=f'Extraction {extract_done}/{extract_total}', progress=pct, done=extract_done, total=extract_total, detail=tr('Checksum vérifié', 'Checksum verified'))
            restored=0;skipped=[];settings_root=self.settings_dir.resolve()
            privileged=bool(self.user is not None and getattr(self.user,'privileged',False))
            rollback_root=Path(tempfile.mkdtemp(prefix='.gamedeck-restore-rollback-',dir=str(self.settings_dir)))
            committed=[]
            try:
                commit_total=len(expected);commit_step=max(1,commit_total//100) if commit_total else 1
                self._emit(progress, phase='restore', current=tr(f'Restauration 0/{commit_total}', f'Restoring 0/{commit_total}'), progress=64, done=0, total=commit_total, detail=tr('Écriture transactionnelle', 'Transactional write'))
                for index,(rel,meta) in enumerate(expected.items(),1):
                    src_file=stage/rel
                    if not src_file.is_file():raise RuntimeError(tr(f'Fichier manquant : {rel}', f'Missing file: {rel}'))
                    if privileged and Path(rel).name in TRUST_FILES:
                        # The backend runs as root. These files decide which code root
                        # installs and runs (plugin update repo/key/auto-install, provider
                        # registry trust). A backup is a user-writable file: never let it
                        # replace them. The current trust configuration is kept.
                        skipped.append(rel);continue
                    dest=self.settings_dir/rel;resolved=dest.resolve(strict=False)
                    if resolved!=settings_root and settings_root not in resolved.parents:
                        raise RuntimeError(tr(f'Destination de restauration hors réglages : {rel}', f'Restore destination outside the settings: {rel}'))
                    old=rollback_root/rel;existed=dest.is_file() and not dest.is_symlink()
                    if dest.exists() or dest.is_symlink():
                        if not existed:
                            raise RuntimeError(tr(f'Destination de restauration non régulière : {rel}', f'Restore destination not regular: {rel}'))
                        old.parent.mkdir(parents=True,exist_ok=True)
                        atomic_copy_file(dest,old,0o600)
                    committed.append((dest,old,existed))
                    # settings_dir is backend-internal state, never a Decky-user
                    # tree. An earlier version used the user-ownership primitives here, so in root
                    # mode every restore failed on the first root-owned directory
                    # ("Dossier non détenu par l’utilisateur Decky") and was rolled back.
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    atomic_copy_file(src_file,dest,0o600)
                    restored+=1
                    if index==1 or index==commit_total or index%commit_step==0:
                        pct=64+int(32*index/max(1,commit_total))
                        self._emit(progress, phase='restore', current=tr(f'Restauration {index}/{commit_total}', f'Restoring {index}/{commit_total}'), progress=pct, done=index, total=commit_total, detail=tr(f'{restored} restauré(s) · {len(skipped)} protégé(s)', f'{restored} restored · {len(skipped)} protected'))
            except BaseException:
                rollback_errors=[]
                for dest,old,existed in reversed(committed):
                    try:
                        if existed:
                            if not old.is_file():raise RuntimeError(f'copie rollback manquante : {old}')
                            dest.parent.mkdir(parents=True,exist_ok=True)
                            os.replace(old,dest)
                        else:
                            dest.unlink(missing_ok=True)
                    except Exception as rex:
                        rollback_errors.append(f'{dest}: {rex}')
                if rollback_errors:
                    self._log('error','rollback restauration état incomplet : '+'; '.join(rollback_errors[-10:]))
                raise
            finally:
                shutil.rmtree(rollback_root,ignore_errors=True)
            self._log('warning', f'état GameDeck restauré depuis {src}; rechargement Decky requis')
            out={'ok':True,'restored':restored,'backup_before_restore':pre.get('path'),'restart_required':True,'source_version':manifest.get('version') or ''}
            if skipped:
                out['skipped_trust']=skipped
                out['warning']=tr('Réglages de confiance non restaurés par sécurité (dépôt de mise à jour du plugin, modules de sources) : les reconfigurer si besoin', 'Trust settings not restored, for safety (plugin update repository, source modules): set them again if needed')
            self._emit(progress, phase='done', current=tr('Restauration terminée', 'Restore finished'), progress=100, done=len(expected), total=len(expected), detail=tr(f'{restored} fichier(s) restauré(s) · rechargement Decky requis', f'{restored} file(s) restored · Decky reload needed'))
            return out
        except zipfile.BadZipFile:
            return {'ok':False,'error':tr('Archive ZIP invalide', 'Invalid ZIP archive')}
        except Exception as e:
            return {'ok':False,'error':redact_text(e)}
        finally:
            shutil.rmtree(stage,ignore_errors=True)
