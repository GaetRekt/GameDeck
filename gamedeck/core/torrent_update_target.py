"""Authorization and destination policy for update jobs."""
from pathlib import Path
from .catalog_common import release_matches_game;from .i18n import tr
class TorrentUpdateTargetMixin:
    def _validate_update_identity(self, j, candidate=None):
        """Execution-time guard, fresh installs and updates alike: old queued jobs must not bypass release filtering."""
        cid=str(j.get('catalog_id') or '').strip()
        if not cid:return True
        entry=self.catalog.get(cid) if cid and self.catalog else None
        if not isinstance(entry,dict):
            return True  # legacy jobs without a catalog row keep the old path safety boundary
        # With the catalogue identity the job was queued with, as when the card listed the release.
        row={k:j.get(k) for k in ('title','identity_title','steam_appid','store_appid','canonical_game_id','catalog_identity','identity_ambiguous')}
        provenance=str(j.get('catalog_source_id') or j.get('source_id') or '').strip()
        if (provenance or j.get('update_mode')) and row.get('title') and not release_matches_game(entry,row):
            action='Mise à jour' if j.get('update_mode') else 'Installation'
            raise RuntimeError(tr(f"{action} bloquée : la source « {row.get('title')} » ne correspond pas au jeu « {entry.get('title') or cid} »", f"{'Update' if j.get('update_mode') else 'Installation'} blocked: the source « {row.get('title')} » does not match the game « {entry.get('title') or cid} »"))
        info=(candidate or {}).get('installer') if isinstance(candidate,dict) else None
        payload_name=str((info or {}).get('name') or '').strip() if isinstance(info,dict) else ''
        if payload_name:
            payload={'title':payload_name}
            if not release_matches_game(entry,payload):
                action='Mise à jour' if j.get('update_mode') else 'Installation'
                raise RuntimeError(tr(f"{action} bloquée : l’installateur « {payload_name} » ne correspond pas au jeu « {entry.get('title') or cid} »", f"{'Update' if j.get('update_mode') else 'Installation'} blocked: the installer « {payload_name} » does not match the game « {entry.get('title') or cid} »"))
        return True

    def _external_update_allowed(self, j, target):
        """Authorize exactly one external adopted installation path, never an arbitrary path."""
        if not (j.get('update_mode') and j.get('adopted_external_update')):
            return False
        gid = str(j.get('update_target_game_id') or '')
        game = self.installer.library.get(gid) if gid else None
        if not game or not ((game.get('adopted_shortcut') and game.get('adopted_external')) or game.get('steam_native_link')):
            return False
        if game.get('steam_native_link'):
            from .steam_native_install import native_update_target_matches
            return native_update_target_matches(self.home,game,target)
        raw = str(game.get('install_dir') or '').strip()
        if not raw:
            return False
        try:
            expected = Path(raw).expanduser().resolve()
            actual = Path(target).expanduser().resolve()
            home = Path(self.home).resolve()
        except OSError:
            return False
        from .steam_native import unsafe_install_root
        if actual != expected or actual in {Path('/'), home, home.parent} or unsafe_install_root(actual, home):
            return False
        online=getattr(self.installer,'_external_root_online',None)
        if callable(online) and not online(actual):
            return False
        return actual.is_dir()

    def _update_path_allowed(self, j, target):
        return self.installer._managed(target) or self._external_update_allowed(j, target)

    def _final_dir(self, j):
        """Default install folder of a job, honouring a per-install drive choice."""
        from .install_folder_name import final_dir   # Named after the game, chosen once per job
        return final_dir(self, j)

    def _update_target(self, j):
        """Authorized absolute directory targeted by an update job, None for a fresh install."""
        if not j.get('update_mode'):
            return None
        raw = str(j.get('update_target_dir') or '').strip()
        if not raw:
            raise RuntimeError(tr('Dossier de mise à jour inconnu', 'Unknown update folder'))
        target = Path(raw)
        if not target.is_absolute() or not self._update_path_allowed(j, target):
            raise RuntimeError(tr(f'Destination de mise à jour non autorisée : {target}', f'Update destination not allowed: {target}'))
        # An update is an overlay onto an existing installation, never a fresh install.
        # If the recorded directory disappeared (deleted game, offline volume, stale
        # mountpoint), recreating it would apply only the patch and falsely mark an
        # incomplete tree as installed. Refuse before extraction creates anything.
        if target.is_symlink() or not target.is_dir():
            raise RuntimeError(tr(f'Dossier du jeu indisponible : {target}', f'Game folder unavailable: {target}'))
        return target
