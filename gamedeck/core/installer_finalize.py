"""Blocking filesystem finalizers for Installer backends."""
import errno
import shutil
import os
import shlex
import stat
from pathlib import Path

from .safety import is_within, safe_id
from .user_context import safe_copy_file, safe_write_text
from .redaction import redact_text
from .version_override import clear_manual_version
from .i18n import tr


class InstallerFinalizeMixin:
    def _install_generated_demo_sync(self, item):
        dest = Path(item.get('_root') or self.root) / item['id']
        if self.user:
            self.user.ensure_dir(dest)
        else:
            dest.mkdir(parents=True, exist_ok=True)
        final = dest / 'gamedeck-test.sh'
        script = (
            '#!/usr/bin/env bash\nmkdir -p "$HOME/Games/GameDeck/Runtime"\n'
            'date -Is > "$HOME/Games/GameDeck/Runtime/demo-launched.txt"\n'
            "if command -v zenity >/dev/null; then zenity --info --title='GameDeck' --text='Test GameDeck lancé avec succès.'; else sleep 2; fi\n"
        )
        if self.user:
            self.user.write_text(final, script, 0o755)
        else:
            safe_write_text(final, script, 0o755)
        game = self._game(item, final, dest)
        game, staged = self._stage(game)
        return {'ok': True, 'game': game, 'steam': staged, 'demo': True}

    def _apply_http_update_sync(self, item, src):
        target = self._authorized_update_target(item)
        existing = self.library.get(str(item.get('update_target_game_id') or ''))
        if not existing:
            raise RuntimeError(tr('Jeu cible introuvable', 'Target game not found'))
        old = Path(str(existing.get('executable') or ''))
        archive_suffixes = ('.zip', '.7z', '.rar', '.tar', '.tar.gz', '.tar.xz', '.tgz', '.txz')
        low = src.name.lower()
        if any(low.endswith(x) for x in archive_suffixes):
            raise RuntimeError(tr('Mise à jour HTTP archive : utiliser le pipeline analysé/torrent pour conserver le rollback', 'HTTP archive update: use the analysed/torrent pipeline to keep the rollback'))
        dest_file = old if old.is_file() and (old.suffix.lower() == src.suffix.lower() or old.name.lower() == src.name.lower()) else target / src.name
        from .adopted_update import refuse_other_file;refuse_other_file(existing, old, src, dest_file)   # Before anything is written
        if not is_within(dest_file, target, allow_equal=False):
            raise RuntimeError(tr('Fichier de mise à jour hors du dossier adopté', 'Update file outside the adopted folder'))
        if not self.update_safety:
            raise RuntimeError(tr('Gestionnaire transactionnel de mise à jour indisponible', 'Transactional update manager unavailable'))
        meta = {
            'game_id': existing.get('id'), 'catalog_id': item.get('catalog_id'),
            'from_version': item.get('update_from_version') or existing.get('version'),
            'to_version': item.get('version'), 'provider': item.get('provider'),
            'source_id': item.get('id'), 'library_before': existing, 'automatic': item.get('automatic_update') is True,
        }
        result = self.update_safety.apply_file(
            src, dest_file, f"http-update-{safe_id(existing.get('id'))}", meta,
            keep_snapshot=bool(self.settings and self.settings.get().get('update_backup')) or item.get('automatic_update') is True,
            snapshot_key=safe_id(existing.get('id')),
        )
        try:
            src.unlink(missing_ok=True)
        except OSError:
            pass
        if self.downloads and hasattr(self.downloads, 'release_artifact'):
            self.downloads.release_artifact(src)
        if self.user:
            self.user.own(dest_file)
        game = {
            **existing, 'executable': str(dest_file), 'install_dir': str(target),
            'version': item.get('version') or existing.get('version'),
            'catalog_id': item.get('catalog_id') or existing.get('catalog_id'),
            'catalog_provider': item.get('catalog_provider') or item.get('provider') or existing.get('catalog_provider'),
            'catalog_source_id': item.get('catalog_source_id') or item.get('id') or existing.get('catalog_source_id'),
            'origin_source': item.get('origin_source') or existing.get('origin_source'),
        }
        if existing.get('steam_native_link'):
            game.update({'executable':existing.get('executable') or '','runner':existing.get('runner') or 'native','launch_backend':'steam-native','steam_native_link':True,'adopted_external':True,'steam_appid':existing.get('steam_appid'),'store_appid':existing.get('store_appid')})
        if item.get('version'):
            clear_manual_version(game)
        game, staged = self._stage(game)
        return {'ok': True, 'game': game, 'steam': staged, 'update': True, 'update_snapshot': result.get('snapshot_id') or '', 'direct_http': True}

    def _finalize_http_install_sync(self, item, src):
        # Named after the game, not its source id; « Écraser » moves the old folder aside until it worked
        from .install_folder_name import fresh_folder_for
        dest, aside = fresh_folder_for(Path(item.get('_root') or self.root), item.get('install_title') or item.get('title'), item['id'], self.home,
                                       item.get('folder_choice') or '', self.library.list() if self.library else ())
        try:result = self._finalize_http_into(item, src, dest)
        except BaseException:
            if aside:shutil.rmtree(dest, ignore_errors=True);aside.rename(dest)
            raise
        if aside:(shutil.rmtree(aside, ignore_errors=True) if result.get('ok') else (shutil.rmtree(dest, ignore_errors=True), aside.rename(dest)))
        return result

    def _finalize_http_into(self, item, src, dest):
        if self.user:
            self.user.ensure_dir(dest)
        else:
            dest.mkdir(parents=True, exist_ok=True)
        final = dest / src.name
        # rename/replace never follows a symlink planted at `final`; shutil.move would move
        # the payload *into* a linked directory. Cross-device: safe copy.
        try:
            os.replace(src, final)
        except OSError as exc:
            if exc.errno != errno.EXDEV:
                raise
            (self.user.copy_file if self.user else safe_copy_file)(src, final, 0o600)
            src.unlink(missing_ok=True)
        if self.downloads and hasattr(self.downloads, 'release_artifact'):
            self.downloads.release_artifact(src)
        needs_exec = bool(item.get('executable') or final.suffix.lower() in {'.appimage', '.sh', '.run'})
        if self.user:
            self.user.own(dest, recursive=True)
            if needs_exec:
                result = self.user.run(['chmod', 'u+x', '--', str(final)], capture_output=True, text=True, timeout=10)
                if result.returncode:
                    return {'ok': False, 'error': redact_text((result.stderr or result.stdout or tr('chmod a échoué', 'chmod failed')).strip())}
        elif needs_exec:
            final.chmod(final.stat().st_mode | stat.S_IEXEC)
        game = self._game(item, final, dest)
        self._apply_runner_preferences(game)
        game, staged = self._stage(game)
        return {'ok': True, 'game': game, 'steam': staged}

    def _finish_gog_install_sync(self, item, dest):
        if self.user:
            self.user.own(dest, recursive=True)
        candidates = self._candidates(dest)
        if not candidates:
            return {'ok': False, 'error': tr('Installation GOG terminée mais aucun exécutable détecté', 'GOG installation finished but no executable was found'), 'install_dir': str(dest)}
        game = self._game({**item, 'executable_candidates': [str(x) for x in candidates[:50]]}, candidates[0], dest)
        self._apply_runner_preferences(game)
        game, staged = self._stage(game)
        return {'ok': True, 'game': game, 'steam': staged, 'candidates': [str(x) for x in candidates[:50]]}

    def _finish_flatpak_install_sync(self, item, flatpak, appid, remote, pre):
        dest = Path(item.get('_root') or self.root) / item['id']
        if self.user:
            self.user.ensure_dir(dest)
        else:
            dest.mkdir(parents=True, exist_ok=True)
        wrapper = dest / 'launch-flatpak.sh'
        script = '#!/usr/bin/env bash\nset -e\nexec ' + shlex.quote(flatpak) + ' run ' + shlex.quote(appid) + ' "$@"\n'
        if self.user:
            self.user.write_text(wrapper, script, 0o755, names=True)
        else:
            safe_write_text(wrapper, script, 0o755, names=True)
        game = self._game({
            **item, 'runner': 'native', 'flatpak_app_id': appid, 'flatpak_remote': remote,
            'launch_backend': 'flatpak', 'wrapper_dir': str(dest), 'flatpak_preinstalled': bool(pre),
        }, wrapper, dest)
        game, staged = self._stage(game)
        return {'ok': True, 'game': game, 'steam': staged, 'flatpak': appid}

    def _finish_itch_install_sync(self, item, svc, result):
        folder = Path(result.get('install_folder') or '')
        cave = str(result.get('cave_id') or '')
        if not cave:
            return {'ok': False, 'error': tr('itch.io installé mais butlerd n’a pas retourné de caveId', 'itch.io installed but butlerd returned no caveId'), 'install_dir': str(folder)}
        wrapper_dir = Path(item.get('_root') or self.root) / item['id']
        wrapper = wrapper_dir / 'launch-itch.sh'
        prereqs = self.home / 'Games' / 'GameDeck' / 'ItchPrereqs'
        script = (
            '#!/usr/bin/env bash\nset -e\nexec ' + shlex.quote(str(svc.butler_path)) + ' --json --dbpath ' +
            shlex.quote(str(svc.db_path)) + ' launch --cave ' + shlex.quote(cave) +
            ' --prereqs-dir ' + shlex.quote(str(prereqs)) + ' "$@"\n'
        )
        if self.user:
            self.user.ensure_dir(wrapper_dir)
            self.user.ensure_dir(prereqs)
            self.user.write_text(wrapper, script, 0o755, names=True)
            if folder.is_dir():
                self.user.own(folder, recursive=True)
        else:
            wrapper_dir.mkdir(parents=True, exist_ok=True)
            prereqs.mkdir(parents=True, exist_ok=True)
            safe_write_text(wrapper, script, 0o755, names=True)
        candidates = self._candidates(folder) if folder.is_dir() else []
        enriched = {
            **item, 'runner': 'native', 'launch_backend': 'butler', 'itch_cave_id': cave,
            'wrapper_dir': str(wrapper_dir), 'executable_candidates': [str(x) for x in candidates[:50]],
        }
        game = self._game(enriched, wrapper, folder)
        game, staged = self._stage(game)
        return {'ok': True, 'game': game, 'steam': staged, 'candidates': [str(x) for x in candidates[:50]]}
