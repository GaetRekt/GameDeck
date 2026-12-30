"""Update history, snapshots and rollback behavior for TorrentPipeline."""
import time
from pathlib import Path

from .safety import is_within, safe_id
from .redaction import redact_text
from .i18n import tr


class TorrentUpdateHistoryMixin:
    def _say_update(self, job, outcome):
        from .update_outcome import say_update; say_update(self, job, outcome)   # history, never a toast

    def expire_automatic_copies(self, now=None):
        from .update_outcome import expire_automatic_copies; return expire_automatic_copies(self, now)

    def _record_update_history(self, j, game):
        if not j.get('update_mode'):
            return
        current = self.get(j.get('id'), False) or j
        row = {
            'id': f"{j.get('id')}-{time.time_ns()}", 'job_id': j.get('id'), 'game_id': game.get('id'),
            'catalog_id': j.get('catalog_id') or game.get('catalog_id'), 'at': time.time(), 'action': 'update',
            'from_version': j.get('update_from_version'), 'to_version': j.get('version') or game.get('version'),
            'provider': j.get('provider'), 'source_id': j.get('source_id'), 'executable': game.get('executable'),
            'snapshot_id': current.get('update_snapshot') or '', 'manifest_id': current.get('update_manifest') or '',
            'repair': bool(j.get('repair_mode')),
        }

        def add(rows):
            if any(x.get('job_id') == row['job_id'] and x.get('action') == 'update' for x in rows):
                return
            rows.append(row)
            del rows[:-200]
        self.update_history.mutate(add)

    def update_history_for(self, game_id='', catalog_id=''):
        rows = self.update_history.load()
        if game_id:
            rows = [x for x in rows if x.get('game_id') == game_id]
        if catalog_id:
            rows = [x for x in rows if x.get('catalog_id') == catalog_id]
        return sorted(rows, key=lambda x: float(x.get('at') or 0), reverse=True)

    def update_snapshots_for(self, game_id):
        return self.update_safety.list_snapshots(safe_id(game_id))

    def update_manifests_for(self, game_id):
        return self.update_safety.list_manifests(safe_id(game_id))

    def update_safety_status(self):
        status = self.update_safety.status()
        status['history_entries'] = len(self.update_history.load())
        return status

    def clear_update_snapshots(self, game_id=''):
        return self.update_safety.clear_snapshots(safe_id(game_id) if game_id else '')

    def rollback_update(self, game_id):
        lib = self.library or getattr(self.installer, 'library', None)
        game = lib.get(game_id) if lib else None
        if not game:
            return {'ok': False, 'error': tr('Jeu installé introuvable', 'Installed game not found')}
        for job in self.store.load():
            if job.get('status') == 'installing' and job.get('update_target_game_id') == game_id:
                return {'ok': False, 'error': tr('Une mise à jour est en cours pour ce jeu', 'An update is under way for this game')}
        snaps = self.update_snapshots_for(game_id)
        if not snaps:
            return {'ok': False, 'error': tr('Aucune sauvegarde de mise à jour disponible', 'No update backup available')}
        snap = snaps[0]
        # A snapshot only describes the state before its update. If a newer update
        # was applied without a backup, restoring it would mix two versions on disk.
        last = next((x for x in self.update_history_for(game_id) if x.get('action') == 'update' or (x.get('action') == 'update-beside' and x.get('applied'))), None)
        if last and str(last.get('snapshot_id') or '') != snap['id']:
            return {'ok': False, 'error': tr('La dernière mise à jour n’a pas de sauvegarde : retour arrière impossible sans mélanger deux versions', 'The last update has no backup: going back is impossible without mixing two versions')}
        try:
            info = self.update_safety.snapshot_info(snap['id'])
            meta = info.get('metadata') or {}
            before = meta.get('library_before') or {}
            if not before:
                return {'ok': False, 'error': tr('Copie sans les informations de la bibliothèque', 'Copy without the library’s information')}
            if before.get('id') != game_id:
                return {'ok': False, 'error': tr('Copie faite pour un autre jeu', 'Copy made for another game')}
            try:
                tgt = str((info.get('journal') or {}).get('target') or '')
                cur = str(game.get('install_dir') or '')
                same_dir = bool(tgt and cur) and is_within(Path(tgt), Path(cur), allow_equal=True)
            except OSError:
                same_dir = False
            if not same_dir:
                return {'ok': False, 'error': tr('Le jeu a été déplacé depuis cette sauvegarde : retour arrière impossible', 'The game was moved since this backup: going back is impossible')}
            online = getattr(self.installer, '_external_root_online', None)
            if callable(online) and not online(Path(cur)):
                return {'ok': False, 'error': tr('Stockage du jeu indisponible : reconnecter le volume avant le retour arrière', 'Game storage unavailable: reconnect the volume before going back')}
            r = self.update_safety.rollback_snapshot(snap['id'])
            # Never rewrite state when the on-disk rollback failed.
            if not isinstance(r, dict) or not r.get('ok'):
                err = redact_text((r or {}).get('error')) if isinstance(r, dict) and (r or {}).get('error') else None
                return {'ok': False, 'error': tr('Retour arrière des fichiers impossible', 'Cannot put the files back') + (f' : {err}' if err else '') + tr(' — rien n’a été modifié dans la bibliothèque', ' — nothing was changed in the library')}
            from .payload_record import after_rollback;after_rollback(self, tgt)  # The file record describes the restored version again.
            lib.add(before)
            steam = getattr(self.installer, 'steam', None)
            staged = steam.stage(before) if steam else None
            if staged and hasattr(lib, 'merge'):
                lib.merge(before['id'], {'steam_launcher': staged.get('launcher'), 'steam_desktop': staged.get('desktop')})
            restored = (lib.get(before['id']) if lib else None) or before
            if self.catalog and meta.get('catalog_id'):
                try:
                    self.catalog.mark_installed(meta['catalog_id'], restored)
                except Exception as ex:
                    self._log('error', f'catalog rollback mark_installed: {redact_text(ex)}')

            def add_rollback(rows):
                rows.append({
                    'id': f"rollback-{time.time_ns()}", 'game_id': game_id, 'catalog_id': meta.get('catalog_id'),
                    'at': time.time(), 'action': 'rollback', 'from_version': game.get('version'),
                    'to_version': restored.get('version'), 'snapshot_id': snap['id'],
                })
                del rows[:-200]
            self.update_history.mutate(add_rollback)
            return {'ok': True, 'game': restored, 'snapshot': snap}
        except Exception as ex:
            return {'ok': False, 'error': redact_text(ex)}
