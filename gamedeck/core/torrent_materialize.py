"""Payload materialization and library registration for TorrentPipeline."""
import shutil;import stat
from pathlib import Path
from .safety import is_elf, safe_id; from .install_cancel import registration; from .local_payload import owned_payload
from .move_delete import require_online
from .torrent_install_trace import TorrentInstallTraceMixin
from .version_override import clear_manual_version
from .adopted_update import adopted_launch_keep, held_beside; from .transfer_superseded import sweep as sweep_superseded
from .installation_title import installation_title;from .i18n import tr
class TorrentMaterializeMixin(TorrentInstallTraceMixin):
    def _game_id(self, job):
        return safe_id(job.get('update_target_game_id') or job.get('source_id') or job['id'])
    @registration
    def _register(self, job, executable, runner, install_dir, compat_tool=''):
        self._trace_install(job['id'], 'launcher-detected', 'Lanceur détecté avant enregistrement', launcher=executable, install_dir=install_dir, runner=runner)
        native_existing=self.installer.library.get(str(job.get('update_target_game_id') or '')) if job.get('update_mode') else None
        if self.user and not (native_existing or {}).get('steam_native_link'):
            self.user.own(install_dir, recursive=True)
        if (beside := held_beside(self, job, executable, install_dir)) is not None:return beside   # Steam still launches the former file of an adopted game
        recipe = job.get('recipe') or {}
        item = {
            'id': self._game_id(job), 'title': installation_title(job, self.catalog),
            'provider': job.get('provider') or 'torrent', 'version': job.get('version'),
            'description': job.get('description'), 'artwork': job.get('artwork'),
            'runner': runner, 'catalog_id': job.get('catalog_id'),
            'prefix': job.get('prefix') if runner in {'wine', 'proton', 'umu'} else None,
            'catalog_provider': job.get('catalog_provider'),
            'catalog_source_id': job.get('catalog_source_id'),
            'umu_gameid': recipe.get('umu_gameid') or None,
            'store': recipe.get('store') or None,
            'origin_source': job.get('origin_source') or job.get('source_name') or recipe.get('origin_source'),
            'coop': job.get('coop'), 'multiplayer': job.get('multiplayer'), 'source_identity':job.get('source_identity'), 'trial':job.get('trial'),
        }
        if compat_tool:item['compat_tool'] = compat_tool
        game = self.installer._game(item, executable, install_dir)
        existing = self.installer.library.get(game.get('id')) if job.get('update_mode') else None
        if not existing and job.get('catalog_id'):
            existing = next((row for row in self.installer.library.list()
                             if str(row.get('catalog_id') or '') == str(job.get('catalog_id') or '')
                             and not row.get('adopted_external')), None)
        if existing:
            keep = {key: existing[key] for key in ('title', 'artwork', 'compat_tool') if existing.get(key)}
            if existing.get('steam_native_link'):
                keep.update({'executable':existing.get('executable') or '','runner':existing.get('runner') or 'native','launch_backend':'steam-native','steam_native_link':True,'adopted_external':True,'steam_appid':existing.get('steam_appid'),'store_appid':existing.get('store_appid')})
            else:
                keep.update(adopted_launch_keep(existing))
            old_exe = str(existing.get('executable') or '').lower().endswith('.exe')
            new_exe = str(executable).lower().endswith('.exe')
            if existing.get('runner') and old_exe == new_exe:
                keep['runner'] = existing['runner']
            game = {**existing, **game, **keep, 'id': existing.get('id') or game.get('id'), **({'source_identity':game.get('source_identity')} if existing.get('source_identity') is not None else {})}
            if job.get('version'):
                clear_manual_version(game)
        from .launch_mode_install import attach_install_modes; from .account_notice import install_done
        game = attach_install_modes(self.installer, game, job, existing); from .delivered_edition import stamp; game = stamp(game, install_dir, self.catalog)
        game, staged = self.installer._stage(game)
        self._trace_install(job['id'], 'library-commit', 'Jeu enregistré dans la bibliothèque et raccourci Steam préparé', game_id=game.get('id') or '', launcher=game.get('executable') or executable, install_dir=game.get('install_dir') or install_dir, runner=game.get('runner') or runner, version=game.get('version') or job.get('version') or '', steam_appid=game.get('steam_appid') or 0)
        if self.catalog and job.get('catalog_id'):
            try:
                self.catalog.mark_installed(job['catalog_id'], game)
            except Exception as exc:
                self._log('error', f'catalog mark_installed {job.get("catalog_id")}: {exc}')
        patched = self._patch(
            job['id'], status='installed', installed_game_id=game['id'],
            installed_executable=str(game.get('executable') or executable), error=None, install_progress=100,
            install_message=install_done(game),
        )
        self._record_update_history(job, game); sweep_superseded(self, job)   # older failed lines of this game leave the list
        self._trace_install(job['id'], 'complete', 'Installation terminée', install_dir=game.get('install_dir') or install_dir)
        patched = self.get(job['id'], False) or patched
        return {'ok': True, 'game': game, 'steam': staged, 'torrent_job': patched}
    def _fresh_dest(self, job):
        dest = self._update_target(job) or self._final_dir(job)
        if dest.exists():
            if not self._update_path_allowed(job, dest):
                raise RuntimeError(tr(f'Destination non autorisée : {dest}', f'Destination not allowed: {dest}'))
            if dest.is_symlink() or not dest.is_dir():
                raise RuntimeError(tr(f'Destination existante invalide : {dest}', f'Invalid existing destination: {dest}'))
            require_online(getattr(self.installer, 'storage', None), dest)
        self._ensure_dir(dest.parent)
        return dest

    def _materialize_payload(self, job, source_root):
        """Move (or copy while seeding) the acquired payload into the install root."""
        keep = self._keep_payload(job); copy = keep or not owned_payload(self, job, source_root)   # A file of the user's is copied, never moved
        dest = self._fresh_dest(job)
        self._trace_install(job['id'], 'materialize-plan', 'Préparation du placement final des fichiers', source=source_root, destination=dest, action=('copy' if copy else 'move'), update=bool(job.get('update_mode')))
        if not keep:
            self._drop_torrent(job, False)
        existing_destination = dest.exists()
        if job.get('update_mode') or existing_destination:
            self._ensure_dir(dest)
            relabel='mise à jour' if job.get('update_mode') else 'réinstallation'
            txlabel='portable-update' if job.get('update_mode') else 'portable-reinstall'
            if source_root.is_dir():
                self._trace_install(job['id'], 'update-overlay', f'Application de l’overlay de {relabel}', source=source_root, destination=dest, existing=existing_destination)
                self._apply_update_overlay(job, source_root, dest, txlabel, move_source=not copy)
            else:
                self._trace_install(job['id'], 'update-file', f'Application du fichier de {relabel}', source=source_root, destination=dest / source_root.name, existing=existing_destination)
                self._apply_update_file(job, source_root, dest / source_root.name, txlabel)
            if not keep:
                self._cleanup_staging(job)
                self._trace_install(job['id'], 'cleanup', 'Staging de téléchargement nettoyé après placement')
            return dest
        if source_root.is_dir():
            (shutil.copytree if copy else shutil.move)(str(source_root), str(dest))
        else:
            self._ensure_dir(dest)
            (shutil.copy2 if copy else shutil.move)(str(source_root), str(dest / source_root.name))
        self._trace_install(job['id'], 'materialize-done', 'Fichiers placés dans le dossier final', source=source_root, destination=dest, action=('copy' if copy else 'move'))
        if not keep:
            self._cleanup_staging(job)
            self._trace_install(job['id'], 'cleanup', 'Staging de téléchargement nettoyé')
        return dest
    @staticmethod
    def _make_exec(executable):
        executable = Path(executable)
        try:
            if executable.suffix.lower() in {'.appimage', '.sh', '.run', '.x86_64', '.x86'} or is_elf(executable):
                executable.chmod(executable.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError:
            pass
