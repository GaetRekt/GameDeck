"""Uninstall policy for Installer."""
import asyncio
import shutil
import subprocess
from pathlib import Path

from .safety import safe_id
from .move_delete import MoveVolumeOffline, remove_tree as remove_tree_mountsafe
from .redaction import redact_text
from .i18n import tr


class InstallerUninstallMixin:
    def _remove_tree(self, path):
        path = Path(path)
        if not path.exists():
            return True
        if not self._managed(path):
            self._log('error', f'uninstall: {path} hors des dossiers GameDeck, non supprimé')
            return False
        remove_tree_mountsafe(getattr(self, 'storage', None), path)
        return True

    def uninstall(self, game_id, allow_adopted_external=False):
        game = self.library.get(game_id)
        if not game:
            return {'ok': False, 'error': 'Not found'}
        if game.get('steam_native_link'):
            return {'ok': False, 'error': tr('Jeu Steam natif lié : le Catalogue ne supprime jamais les fichiers possédés par Steam.', 'Linked native Steam game: the Catalog never deletes files owned by Steam.'), 'requires_detach': True, 'steam_native': True}
        # Adopted shortcuts normally remain non-destructive. The game sheet may expose
        # an explicit "Désinstaller les fichiers" action; only that opt-in can cross
        # this boundary, and only for a path strictly inside an allowed GameDeck root.
        if game.get('adopted_external') and not allow_adopted_external:
            return {'ok': False, 'error': tr('Installation adoptée : utiliser Détacher pour arrêter la gestion sans supprimer le jeu.', 'Adopted installation: use Detach to stop managing it without deleting the game.'), 'requires_detach': True}
        if game.get('adopted_external') and allow_adopted_external:
            adopted_path=game.get('wrapper_dir') or game.get('install_dir')
            if not adopted_path or not self._managed(adopted_path):
                return {'ok':False,'error':tr('Désinstallation externe refusée : le dossier enregistré est hors des bibliothèques autorisées. Utiliser Détacher pour conserver les fichiers.', 'External uninstall refused: the registered folder is outside the allowed libraries. Use Detach to keep the files.'),'requires_detach':True}
        # A stale /mnt/... directory can exist on the root filesystem after an SSD is
        # unplugged.  Treat that as offline before _remove_tree() sees a missing path;
        # otherwise the durable library entry could be deleted while the real game is
        # merely unavailable and will reappear on reconnect.
        install_path = game.get('wrapper_dir') or game.get('install_dir')
        storage = getattr(self, 'storage', None)
        if install_path and storage is not None and not storage.external_path_available(install_path):
            return {'ok': False, 'offline': True, 'error': tr('Stockage externe indisponible : reconnecter le disque avant de désinstaller le jeu', 'External storage unavailable: reconnect the drive before uninstalling the game')}
        kept = None;from .inno_leftover import app_dirs, remove_dirs;inno_dirs = app_dirs(self, game)   # Inno's folder outside the prefix, read before it goes
        try:
            if game.get('flatpak_app_id'):
                flatpak = shutil.which('flatpak') if not game.get('flatpak_preinstalled') else None
                if flatpak:
                    try:
                        command = [flatpak, 'uninstall', '--user', '--noninteractive', '-y', str(game['flatpak_app_id'])]
                        result = self.user.run(command, capture_output=True, text=True, timeout=1800) if self.user else subprocess.run(command, capture_output=True, text=True, timeout=1800)
                        if result.returncode and 'not installed' not in (result.stderr or '').lower():
                            return {'ok': False, 'error': 'Flatpak uninstall: ' + redact_text((result.stderr or result.stdout or '').strip()[-900:])}
                    except Exception as exc:
                        return {'ok': False, 'error': 'Flatpak uninstall: ' + redact_text(exc)}
                wrapper = game.get('wrapper_dir') or game.get('install_dir')
                if wrapper and not self._remove_tree(wrapper):
                    kept = wrapper
            elif str(game.get('source') or '').startswith('itch') and game.get('itch_cave_id'):
                try:
                    from . import installer as installer_api
                    service_cls = installer_api.ItchService
                    svc = service_cls(self.home, self.settings_dir, game.get('butler_path', ''), self.user) if self.user else service_cls(self.home, self.settings_dir, game.get('butler_path', ''))
                    svc.db_path = Path(game.get('butler_db') or svc.db_path)
                    svc.uninstall(game['itch_cave_id'])
                except Exception as exc:
                    return {'ok': False, 'error': 'itch.io uninstall: ' + redact_text(exc)}
                wrapper = game.get('wrapper_dir') or str(self._install_root() / safe_id(game_id))
                if not self._remove_tree(wrapper):
                    kept = wrapper
            elif game.get('install_dir'):
                if not self._remove_tree(game['install_dir']):
                    kept = game['install_dir']
            kept = kept or remove_dirs(self, inno_dirs)
        except MoveVolumeOffline:
            return {'ok': False, 'offline': True, 'error': tr('Stockage externe indisponible : reconnecter le disque avant de désinstaller le jeu', 'External storage unavailable: reconnect the drive before uninstalling the game')}
        except OSError as exc:   # A drive error midway (EIO, EROFS, EBUSY): the game stays listed and the answer says it; a new try goes on
            return {'ok': False, 'partial': True, 'error': tr('Désinstallation incomplète : des fichiers n’ont pas pu être supprimés (', 'Uninstall incomplete: some files could not be removed (') + redact_text(getattr(exc, 'strerror', None) or exc)[:160] + tr('). Réessayez ; si cela revient, vérifiez le disque.', '). Try again; if it comes back, check the drive.')}
        if self.steam:
            self.steam.unstage(game)
        self.library.remove(game_id)
        from .payload_record import forget; forget(getattr(self, 'update_safety', None), game.get('install_dir'))
        from .uninstall_answer import answer; return answer(game, kept)   # Says which files stay

    async def uninstall_async(self, game_id, allow_adopted_external=False):
        return await asyncio.to_thread(self.uninstall, game_id, allow_adopted_external)
