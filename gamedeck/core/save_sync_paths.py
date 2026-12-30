from pathlib import Path
from .redaction import redact_text
from .i18n import tr


class SaveSyncPathMixin:
    def dest_root(self):
        raw = str((self.settings.get() if self.settings else {}).get('saves_sync_dir') or '').strip()
        return Path(raw).expanduser() if raw else self.home / 'Games' / 'GameDeck' / 'Saves'

    def _dest(self, catalog_id):
        safe = ''.join(c if c.isalnum() or c in '-_.' else '_' for c in str(catalog_id))[:120] or 'game'
        return self.dest_root() / safe

    def _storage_available(self, path):
        from .storage import StorageService
        return StorageService(self.home,self.settings,self.user).external_path_available(path)

    def destination_error(self):
        root=self.dest_root()
        return '' if self._storage_available(root) else tr(f'Volume de synchronisation des sauvegardes indisponible : {root}', f'Save sync volume unavailable: {root}')

    @staticmethod
    def _overlap(a, b):
        try:
            a, b = Path(a).resolve(), Path(b).resolve()
        except (OSError, RuntimeError):
            return False
        return a == b or a in b.parents or b in a.parents

    def validate_save_path(self, raw, dest_root=None):
        raw = str(raw or '').strip()
        if not raw:
            return None, tr('Dossier des sauvegardes du jeu non défini', 'Game saves folder not set')
        p = Path(raw).expanduser()
        if not p.is_absolute():
            return None, tr('Le dossier des sauvegardes doit être un chemin absolu', 'The saves folder must be an absolute path')
        try:
            r, h = p.resolve(), self.home.resolve()
            d = Path(dest_root or self.dest_root()).expanduser().resolve()
        except (OSError, RuntimeError, ValueError) as e:
            return None, tr(f'Chemin invalide : {redact_text(e)}', f'Invalid path: {redact_text(e)}')
        if r == Path('/') or r == h or r in h.parents:
            return None, tr('Dossier des sauvegardes trop large (dossier personnel ou parent)', 'Saves folder too broad (home folder or a parent)')
        if self.user is not None:
            err = self.user.path_error(r)
            if err:
                return None, err
        if not self._storage_available(r):
            return None, tr(f'Volume contenant les sauvegardes du jeu indisponible : {r}', f'Volume holding the game saves unavailable: {r}')
        if self._overlap(r, d):
            return None, tr('Le dossier du jeu et le dossier de synchronisation des sauvegardes ne doivent pas se chevaucher', 'The game folder and the save sync folder must not overlap')
        return p, ''

    def validate_destination(self, raw):
        dest = Path(str(raw or '')).expanduser() if str(raw or '').strip() else self.home / 'Games' / 'GameDeck' / 'Saves'
        try:
            d = dest.resolve()
        except (OSError, RuntimeError, ValueError) as e:
            return tr(f'Chemin invalide : {redact_text(e)}', f'Invalid path: {redact_text(e)}')
        if self.user is not None:
            err = self.user.path_error(d)
            if err:
                return err
        if not self._storage_available(d):
            return tr(f'Volume de synchronisation des sauvegardes indisponible : {d}', f'Save sync volume unavailable: {d}')
        if self.catalog:
            picked = getattr(self.catalog, 'picked', None)
            games = picked(lambda g: {'id': g.get('id'), 'title': g.get('title')}) if callable(picked) else self.catalog.list()
            titles = {str(g.get('id')): str(g.get('title') or g.get('id') or '') for g in games if g.get('id')}
            paths = self.extras.save_paths() if hasattr(self.extras, 'save_paths') else {
                g.get('id'): str(self.extras.config(g.get('id')).get('save_path') or '').strip() for g in games if g.get('id')}
            for cid, save_raw in paths.items():
                if not save_raw:
                    continue
                sp = Path(save_raw).expanduser()
                if not sp.is_absolute():
                    continue
                try:
                    r = sp.resolve()
                except (OSError, RuntimeError):
                    continue
                if self._overlap(r, d):
                    return tr(f'Dossier de synchronisation incompatible avec les sauvegardes de « {titles.get(str(cid)) or cid} » : les dossiers se chevauchent',
                              f'Sync folder incompatible with the saves of « {titles.get(str(cid)) or cid} »: the folders overlap')
        return ''

    def _save_path(self, catalog_id):
        raw = str(self.extras.config(catalog_id).get('save_path') or '').strip()
        return self.validate_save_path(raw)
