"""Transactional signed provider package install/rollback behavior."""
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from .provider_integrity import file_sha256, tree_sha256
from .user_io import safe_read_text
from .redaction import redact_text
from .i18n import tr


class ProviderRegistryInstallMixin:
    def _restore_install_snapshot(self,final,backup,state_before,rows_before):
        """Restore package bytes before reloading the config that verifies them."""
        errors=[];final=Path(final);backup=Path(backup)
        try:
            if final.exists():shutil.rmtree(final)
            if backup.exists():os.replace(backup,final)
        except Exception as exc:errors.append(f'package: {exc}')
        try:self.state.save(state_before)
        except Exception as exc:errors.append(f'état registre: {exc}')
        try:self.providers._save(rows_before)
        except Exception as exc:errors.append(f'configuration providers: {exc}')
        return errors

    @classmethod
    def _safe_extract(cls, archive, dest):
        dest = Path(dest).resolve()
        infos = archive.infolist()
        if len(infos) > cls.MAX_FILES:
            raise RuntimeError(tr('Package provider : trop de fichiers', 'Provider package: too many files'))
        if sum(max(0, info.file_size) for info in infos) > cls.MAX_UNPACKED:
            raise RuntimeError(tr('Package provider : taille décompressée excessive', 'Provider package: unpacked size too large'))
        seen=set()
        for info in infos:
            name = info.filename.replace('\\', '/')
            bare=name[:-1] if name.endswith('/') else name;norm=__import__('posixpath').normpath(bare);fold=norm.casefold()
            if '\x00' in name or len(name)>1024 or not bare or norm!=bare or fold in seen:
                raise RuntimeError(tr('Archive provider : chemin ambigu ou dupliqué', 'Provider archive: ambiguous or duplicated path'))
            seen.add(fold)
            if name.startswith('/') or '..' in Path(name).parts:
                raise RuntimeError(tr('Archive provider dangereuse', 'Unsafe provider archive'))
            out = (dest / name).resolve()
            if out != dest and dest not in out.parents:
                raise RuntimeError(tr('Archive provider hors destination', 'Provider archive outside the destination'))
            if info.flag_bits & 0x1:
                raise RuntimeError(tr('Packages providers chiffrés non pris en charge', 'Encrypted provider packages are not supported'))
            mode = (int(info.external_attr or 0) >> 16) & 0o170000
            if mode and mode not in {0o100000, 0o040000}:
                raise RuntimeError(tr('Type de fichier ZIP interdit dans les providers', 'ZIP file type forbidden in providers'))
        archive.extractall(dest)

    def install(self, pid):
        from . import provider_registry as facade

        registry = self.fetch()
        if not registry.get('ok'):
            return registry
        item = next((row for row in registry['providers'] if str(row.get('id')) == str(pid)), None)
        if not item:
            return {'ok': False, 'error': tr('Provider absent du registre signé', 'Provider missing from the signed registry')}
        if item.get('compatible') is False:
            return {'ok': False, 'error': item.get('compatibility_error') or tr('Provider incompatible avec cette version du Catalogue', 'Provider incompatible with this Catalog version'), 'incompatible': True}
        version = str(item.get('version') or '')[:80]
        if not version:
            return {'ok': False, 'error': tr('Version provider manquante', 'Provider version missing')}
        pid_root = self.root / str(pid)
        try:
            root_resolved = self.root.resolve()
            pid_resolved = pid_root.resolve()
            if pid_resolved == root_resolved or root_resolved not in pid_resolved.parents:
                return {'ok': False, 'error': tr('Chemin provider hors registre du Catalogue', 'Provider path outside the Catalog registry')}
            if pid_root.is_symlink():
                return {'ok': False, 'error': tr('Chemin provider non sûr : lien symbolique refusé', 'Unsafe provider path: symbolic link refused')}
            pid_root.mkdir(parents=True, exist_ok=True)
            if pid_root.is_symlink() or not pid_root.is_dir():
                return {'ok': False, 'error': tr('Chemin provider invalide', 'Invalid provider path')}
        except OSError as exc:
            return {'ok': False, 'error': tr('Chemin provider invalide : ', 'Invalid provider path: ') + redact_text(exc)}

        temp = Path(tempfile.mkdtemp(prefix='gamedeck-provider-'))
        archive_path = temp / 'provider.zip'
        extract = temp / 'extract'
        try:
            facade.download_https(item['url'], archive_path, headers={'User-Agent': 'GameDeck/2.2'}, timeout=60, max_bytes=32 * 1024 * 1024)
            digest,_archive_size=file_sha256(archive_path,max_bytes=32*1024*1024)
            if digest.lower() != str(item['sha256']).lower():
                return {'ok': False, 'error': tr('SHA-256 du package provider invalide', 'Invalid provider package SHA-256')}
            with zipfile.ZipFile(archive_path) as archive:
                self._safe_extract(archive, extract)
            manifest = extract / 'provider.json'
            if not manifest.is_file():
                return {'ok': False, 'error': tr('provider.json manquant', 'provider.json missing')}
            if manifest.stat().st_size > 1024 * 1024:
                return {'ok': False, 'error': tr('provider.json anormalement volumineux', 'provider.json abnormally large')}
            meta = json.loads(safe_read_text(manifest,max_bytes=1024*1024,encoding='utf-8'))
            if str(meta.get('id')) != str(pid) or str(meta.get('version')) != version:
                return {'ok': False, 'error': tr('Identité/version package != registre', 'Package identity/version != registry')}
            entry = str(meta.get('entrypoint') or 'provider.py')
            if '/' in entry or '\\' in entry or not re.fullmatch(r'[A-Za-z0-9_.-]+\.py', entry):
                return {'ok': False, 'error': tr('Entrypoint provider invalide', 'Invalid provider entrypoint')}
            if not (extract / entry).is_file():
                return {'ok': False, 'error': tr('Entrypoint provider manquant', 'Provider entrypoint missing')}

            final = pid_root / version
            staging = final.with_name(version + '.new')
            backup = final.with_name(version + '.install-backup')
            shutil.rmtree(staging, ignore_errors=True)
            shutil.rmtree(backup, ignore_errors=True)
            staging.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(extract, staging)
            signed_caps = list(item.get('capabilities') or [])
            signed_perms = list(item.get('permissions') or [])
            for key, signed in (('capabilities', signed_caps), ('permissions', signed_perms)):
                declared = meta.get(key)
                if declared is not None and list(declared or []) != signed:
                    raise RuntimeError(tr(f'{key} du package != registre signé', f'{key} of the package != signed registry'))
            tree = tree_sha256(staging)
            row = {
                'id': str(pid), 'name': meta.get('name') or item.get('name') or pid, 'version': version,
                'path': str(final), 'entrypoint': entry, 'class': str(meta.get('class') or 'Provider'),
                'capabilities': signed_caps, 'permissions': signed_perms, 'sha256': digest,
                'tree_sha256': tree, 'gamedeck_min': item.get('gamedeck_min') or '',
                'gamedeck_max': item.get('gamedeck_max') or '',
            }
            probe = {**row, 'package_path': str(staging), 'enabled': True, 'type': 'plugin'}
            self.providers._build_plugin(probe, expected_tree=tree)
            state_before = self.state.load()
            rows_before = self.providers._rows()
            try:
                if final.exists():
                    os.replace(final, backup)
                os.replace(staging, final)
                def mutate(state):
                    old = dict(state.get(str(pid)) or {})
                    previous = list(old.get('previous') or [])
                    if old.get('version') and old.get('path') and old.get('version') != version:
                        previous = [{key: old.get(key) for key in self._ROW_KEYS}, *previous][:3]
                    row['previous'] = previous
                    state[str(pid)] = row
                self.state.mutate(mutate)
                config = self.providers.install_plugin_config(row)
                if not config.get('ok') or str(pid) not in self.providers.providers:
                    raise RuntimeError(tr('Provider installé mais impossible à charger', 'Provider installed but cannot be loaded'))
            except Exception as primary:
                rollback=self._restore_install_snapshot(final,backup,state_before,rows_before)
                if rollback:raise RuntimeError(f'{primary} · rollback provider incomplet: {"; ".join(rollback)}') from primary
                raise
            shutil.rmtree(backup, ignore_errors=True)
            return {'ok': True, 'provider': row}
        except Exception as exc:
            return {'ok': False, 'error': redact_text(exc)}
        finally:
            shutil.rmtree(temp, ignore_errors=True)

    def rollback(self, pid):
        state = self.state.load()
        current = dict((state.get(str(pid)) or {}) if isinstance(state, dict) else {})
        previous = list(current.get('previous') or [])
        if not previous:
            return {'ok': False, 'error': tr('Aucune version précédente du provider', 'No previous version of the provider')}
        target = dict(previous[0])
        path = Path(str(target.get('path') or ''))
        if not path.is_dir():
            return {'ok': False, 'error': tr('Package précédent introuvable', 'Previous package not found')}
        expected = str(target.get('tree_sha256') or '').lower()
        if not expected or tree_sha256(path).lower() != expected:
            return {'ok': False, 'error': tr('Intégrité de la version précédente invalide : rollback refusé', 'Integrity of the previous version invalid: rollback refused')}
        compatible, reason = self._compatibility(target)
        if not compatible:
            return {'ok': False, 'error': reason or tr('Version précédente incompatible', 'Previous version incompatible'), 'incompatible': True}
        try:
            self.providers._build_plugin({**target, 'package_path': str(path), 'enabled': True, 'type': 'plugin'}, expected_tree=expected)
        except Exception as exc:
            return {'ok': False, 'error': tr(f'Version précédente non chargeable : {redact_text(exc)}', f'Previous version cannot be loaded: {redact_text(exc)}')}
        target['previous'] = [{key: current.get(key) for key in self._ROW_KEYS}, *previous[1:]][:3]
        state_before = self.state.load()
        rows_before = self.providers._rows()
        try:
            self.state.mutate(lambda data: data.__setitem__(str(pid), target))
            config = self.providers.install_plugin_config(target)
            if not config.get('ok') or str(pid) not in self.providers.providers:
                raise RuntimeError(config.get('error') or tr('Provider rollback chargé de façon incomplète', 'Provider rollback loaded incompletely'))
        except Exception as exc:
            errors=[]
            try:self.state.save(state_before)
            except Exception as restore:errors.append(f'état registre: {restore}')
            try:self.providers._save(rows_before)
            except Exception as restore:errors.append(f'configuration providers: {restore}')
            suffix=tr(f' · restauration incomplète: {"; ".join(errors)}', f' · incomplete restore: {"; ".join(errors)}') if errors else ''
            return {'ok':False,'error':tr(f'Rollback provider annulé : {redact_text(exc)}{redact_text(suffix)}', f'Provider rollback cancelled: {redact_text(exc)}{redact_text(suffix)}'),'recovery_pending':bool(errors)}
        return {'ok': True, 'provider': target, 'rolled_back_from': current.get('version')}

    def uninstall(self, pid):
        removed=self.providers.remove(str(pid))
        if not removed.get('ok'):return removed
        package_root=self.root/str(pid)
        try:
            resolved=package_root.resolve();root=self.root.resolve()
            if package_root.exists() and (resolved==root or root not in resolved.parents):raise RuntimeError(tr('Chemin package provider hors registre', 'Provider package path outside the registry'))
            if package_root.is_dir():shutil.rmtree(package_root)
            if package_root.exists():raise RuntimeError(tr('Package provider non supprimé', 'Provider package not deleted'))
        except Exception as exc:
            return {'ok':False,'error':tr(f'Provider retiré de la configuration mais package conservé : {redact_text(exc)}', f'Provider removed from the configuration but package kept: {redact_text(exc)}'),'cleanup_pending':True}
        self.state.mutate(lambda data:data.pop(str(pid),None))
        return {'ok':True}
