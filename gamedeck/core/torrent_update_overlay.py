"""Safe update overlay/file application policy for TorrentPipeline."""
import shutil
from pathlib import Path

from .move_delete import require_online
from .payload_record import plan_retire, record_fresh, record_overlay
from .safety import safe_id
from .update_outcome import automatic_copy, no_room_for_copy; from .adopted_update import after_overlay, before_overlay


class TorrentUpdateOverlayMixin:
    def _keep_update_backup(self, j=None):
        """The setting « Copie avant mise à jour », or an automatic update applied by itself (update_outcome.automatic_copy)."""
        try:
            return bool(self.settings.get().get('update_backup', False)) or automatic_copy(self, j)
        except Exception:
            return automatic_copy(self, j)

    def _update_metadata(self, j):
        gid = safe_id(j.get('update_target_game_id') or j.get('source_id') or j.get('id') or 'game')
        lib = self.library or getattr(self.installer, 'library', None)
        before = (lib.get(gid) if lib else None) or {}
        return {
            'game_id': gid,
            'catalog_id': j.get('catalog_id') or before.get('catalog_id'),
            'from_version': j.get('update_from_version') or before.get('version'),
            'to_version': j.get('version'),
            'provider': j.get('provider'),
            'source_id': j.get('source_id'),
            'job_id': j.get('id'),
            'library_before': before, 'automatic': j.get('automatic_update') is True,
        }

    def _apply_update_overlay(self, j, src, dst, label='update', progress_cb=None, move_source=False):
        """``move_source``: ``src`` is a disposable staging tree (move-mode overlay)."""
        meta = self._update_metadata(j); delivered = before_overlay(self, j, meta['library_before'], src, dst, automatic_copy(self, j))
        keep = self._keep_update_backup(j)
        plan = self.update_safety.plan_overlay_storage(src, dst, move_source=move_source, keep_snapshot=keep)
        if keep and automatic_copy(self, j):
            no_room_for_copy(self.update_safety, plan, meta)
        self._patch(
            j['id'], install_required_bytes=plan.get('required_bytes', 0),
            install_free_bytes=plan.get('free_bytes', 0),
            install_backup_bytes=plan.get('backup_bytes', 0),
            install_file_count=plan.get('files', 0),
        )
        old = plan_retire(self, j, src, dst, meta['library_before'].get('executable') or '')
        result = self.update_safety.apply_overlay(
            src, dst, f"{label}-{j.get('id') or 'job'}", meta,
            keep_snapshot=keep, snapshot_key=meta['game_id'], plan=plan, progress_cb=progress_cb, move_source=move_source, retire=old.paths,
        )
        self._patch(j['id'], update_snapshot=result.get('snapshot_id') or '', update_manifest=result.get('manifest_id') or '')
        record_overlay(self, j, dst, old, result); after_overlay(self, j, meta['library_before'], delivered)
        return set(result.get('touched') or [])

    def _place_tree(self, job, work, final, label='archive-reinstall'):
        """Fresh placement of an extracted tree.

        A missing destination is renamed into place; an existing one is overlaid like an
        update — payload files replace their counterparts, every other file is kept — instead
        of being swapped out and deleted with the user's saves/mods/configs inside it.
        """
        final = Path(final)
        action = 'overlay' if final.exists() else 'swap'
        self._trace_install(job['id'], 'move-plan', 'Placement du dossier extrait dans la destination finale', source=work, destination=final, action=action)
        if action == 'overlay':
            require_online(getattr(self.installer, 'storage', None), final)
            self._apply_update_overlay(job, work, final, label, move_source=True)
            shutil.rmtree(work, ignore_errors=True)
        else:
            self._swap_dir(work, final)
            record_fresh(self, job, final)
        self._trace_install(job['id'], 'move-done', 'Dossier extrait placé dans la destination finale', source=work, destination=final, action=action)
        return action

    def _apply_update_file(self, j, src, dst, label='update'):
        meta = self._update_metadata(j); delivered = before_overlay(self, j, meta['library_before'], src, dst, automatic_copy(self, j))
        result = self.update_safety.apply_file(
            src, dst, f"{label}-{j.get('id') or 'job'}", meta,
            keep_snapshot=self._keep_update_backup(j), snapshot_key=meta['game_id'],
        )
        plan = result.get('plan') or {}
        self._patch(
            j['id'], update_snapshot=result.get('snapshot_id') or '', update_manifest=result.get('manifest_id') or '',
            install_required_bytes=plan.get('required_bytes', 0),
            install_free_bytes=plan.get('free_bytes', 0),
            install_backup_bytes=plan.get('backup_bytes', 0),
            install_file_count=plan.get('files', 0),
        ); after_overlay(self, j, meta['library_before'], delivered)
        return set(result.get('touched') or [])
