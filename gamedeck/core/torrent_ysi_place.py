"""LinuxRuleZ/YSI placement — rename into a new folder, overlay onto an existing one.

An existing same-name game folder is never refused any more: the payload is laid over it
through the transactional move-mode overlay (payload files replace their counterparts,
every other file — saves, mods, configs — is kept; a failure rolls everything back).
"""
import os
import shutil
from pathlib import Path

from .move_delete import require_online
from .torrent_install_trace import TorrentInstallTraceMixin
from .torrent_ysi_paths import ysi_destination_owner, ysi_fresh_destination
from .torrent_ysi_resume import drop_marker
from .i18n import tr


class TorrentYsiPlaceMixin(TorrentInstallTraceMixin):
    def _ysi_destination_error(self, j, final):
        """'' when the YSI payload may be placed at ``final``, otherwise a user-facing reason."""
        final = Path(final)
        if not (final.exists() or final.is_symlink()):
            return ''
        if final.is_symlink() or not final.is_dir():
            return tr(f'Destination YSI refusée : {final} n’est pas un dossier normal', f'YSI destination refused: {final} is not a normal folder')
        if not self._update_path_allowed(j, final):
            return tr(f'Destination non autorisée : {final}', f'Destination not allowed: {final}')
        if j.get('update_mode'):
            return ''
        owner = ysi_destination_owner(final, getattr(self.installer, 'library', None), j.get('catalog_id') or '')
        if owner:
            return tr(f'Le dossier {final} contient déjà le jeu « {owner} » de la bibliothèque du Catalogue : '
                      'désinstaller ou détacher ce jeu, ou choisir une autre bibliothèque. Aucun fichier n’a été modifié.',
                      f'The folder {final} already holds the game « {owner} » of the Catalog library: '
                      'uninstall or detach that game, or choose another library. No file was changed.')
        return ''

    def _ysi_choose_folder(self, jid, j, final):
        """The player chose, in the preparation, for this very folder. « Écraser » moves it aside — deleted
        after success, back after a failure; « Créer » puts the game into « Name (2) ». A game of the library is
        never overwritten. Without a choice (an update, an older caller) the game is laid over the existing folder, as before."""
        from .install_folder_name import fresh_folder
        from .install_folder_replace import move_aside, replaceable
        library = getattr(self.installer, 'library', None)
        rows = library.list() if library is not None and hasattr(library, 'list') else []
        if str(j.get('folder_choice') or '') == f'replace:{final.name}' and not replaceable(final, rows, self.home):
            aside = move_aside(final.parent, final.name, jid)
            self._patch(jid, replaced_aside=str(aside), replace_target_path=str(final))
            self._trace_install(jid, 'ysi-destination', 'Dossier existant mis de côté (Écraser)', destination=final, aside=aside)
            return final
        fresh = fresh_folder(final.parent, final.name, final.name, self.home)
        self._patch(jid, install_destination=str(fresh))
        self._trace_install(jid, 'ysi-destination', 'Dossier existant gardé : nouveau dossier', destination=fresh)
        return fresh

    def _ysi_place(self, jid, j, expected, final, library_root, work_base, extract_span):
        update = bool(j.get('update_mode'))
        if not update:
            final = ysi_fresh_destination(library_root, expected)
            self._patch(jid, install_destination=str(final))
            self._trace_install(jid, 'ysi-destination', 'Destination dérivée du dossier créé par LinuxRuleZ', library_root=library_root or '', installer_created_dir=expected, destination=final)
        if final is None:
            raise RuntimeError(tr('Destination YSI introuvable', 'YSI destination not found'))
        if not update and (final.exists() or final.is_symlink()) and str(j.get('folder_choice') or '').endswith(f':{final.name}'):final = self._ysi_choose_folder(jid, j, final)   # Only the player's choice; without one, the overlay of an earlier version
        existing = final.exists()
        error = self._ysi_destination_error(j, final)
        if error:
            raise RuntimeError(error)
        action = 'overlay' if existing else 'rename'
        if existing:
            require_online(getattr(self.installer, 'storage', None), final)
        self._trace_install(jid, 'move-plan', 'Placement du jeu YSI', source=expected, destination=final, action=action, existing=existing)
        drop_marker(work_base)  # files leave the staging tree from here: never resume it
        if action == 'overlay':
            message = tr('Application de la mise à jour', 'Applying the update') if update else tr('Fusion avec l’installation existante', 'Merging with the existing installation')
            self._patch(jid, install_stage='overlay', install_stage_progress=0, install_progress=max(extract_span, 80.0), install_message=message, install_eta='', install_eta_seconds=0, install_speed=0)

            def overlay_progress(done, total, rel):
                raw = 100.0 * float(done or 0) / max(1, int(total or 0))
                self._patch(jid, status='installing', install_stage='overlay', install_stage_progress=raw, install_progress=max(80.0, min(99.0, 80.0 + raw * .19)), install_message=message)
            self._apply_update_overlay(j, expected, final, 'ysi-update' if update else 'ysi-reinstall', progress_cb=overlay_progress, move_source=True)
            shutil.rmtree(expected, ignore_errors=True)
        else:
            os.replace(expected, final)
        self._trace_install(jid, 'move-done', 'Jeu YSI placé dans la destination finale', source=expected, destination=final, action=action)
        return final


__all__ = ['TorrentYsiPlaceMixin']
