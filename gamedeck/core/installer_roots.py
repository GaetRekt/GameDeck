"""Install-root persistence and update-target authorization."""
from pathlib import Path
from .atomic_io import atomic_read_text, atomic_write_text
from .safety import is_gamedeck_data_path, is_within, safe_install_name, validate_install_root
from .redaction import redact_text;from .i18n import tr
class InstallerRootsMixin:
    def _known_roots(self):
        try:
            import json
            rows = json.loads(atomic_read_text(self._roots_path,encoding='utf-8',max_bytes=1024*1024))
        except (OSError, ValueError):
            return []
        out = []
        for raw in rows if isinstance(rows, list) else []:
            if isinstance(raw, str) and raw and not validate_install_root(raw, self.home):
                out.append(Path(raw).expanduser())
        return out

    def _remember_root(self, p):
        p = Path(p)
        if p == self.default_root or p in self._known_roots():
            return True
        try:
            import json
            rows = [str(x) for x in self._known_roots()] + [str(p)]
            self.settings_dir.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(rows, ensure_ascii=False)
            atomic_write_text(self._roots_path, payload, 0o600)
            return True
        except OSError as e:
            self._log('warning', f'dossier de bibliothèque non mémorisé ({redact_text(p)}) : {redact_text(e)}')
            return False

    def remember_root(self, p):
        """Persist an already-existing GameDeck library root without creating a missing mount."""
        raw = str(p or '').strip()
        err = validate_install_root(raw, self.home) if raw else tr('Emplacement vide', 'Empty location')
        if err:
            return {'ok': False, 'error': err}
        root = Path(raw).expanduser()
        if not root.is_dir():
            return {'ok': False, 'error': tr(f'Dossier de bibliothèque introuvable : {root}', f'Library folder not found: {root}')}
        if not self._remember_root(root):
            return {'ok': False, 'error': tr(f'Impossible de mémoriser la bibliothèque : {root}', f'Cannot remember the library: {root}')}
        return {'ok': True, 'path': str(root)}

    def _external_root_online(self,path):
        from .storage import StorageService
        return StorageService(self.home,self.settings,self.user).external_path_available(path)

    def _install_root(self, override=None):
        """Install folder: explicit per-install choice (Steam-like drive picker) or
        the default location from the settings. An invalid choice raises instead of
        silently installing somewhere else."""
        if override:
            err = validate_install_root(str(override), self.home)
            if err:
                raise ValueError(tr(f'Emplacement d’installation refusé : {err}', f'Install location refused: {err}'))
            p = Path(str(override)).expanduser()
            if not self._external_root_online(p):
                raise RuntimeError(tr('Stockage externe indisponible : reconnecter le disque avant l’installation', 'External storage unavailable: reconnect the drive before installing'))
            if self.user: self.user.ensure_dir(p)
            else: p.mkdir(parents=True, exist_ok=True)
            self._remember_root(p)
            return p
        cfg = self.settings.get() if self.settings else {}
        raw = (cfg.get('install_root') if self.settings else '') or ''
        p = self.default_root
        if raw:
            err = validate_install_root(raw, self.home)
            if err:
                self._log('error', f'install_root ignoré ({redact_text(raw)}) : {redact_text(err)}')
            else:
                # Resolve remembered removable storage instead of recreating an unmounted path.
                from .storage import StorageService
                storage = StorageService(self.home, self.settings, self.user)
                resolved = storage.resolve_configured_root()
                if resolved.get('migrated'):
                    p = Path(str(resolved['path'])).expanduser()
                    self.settings.update({'install_root':str(p)})
                    storage.remember_configured_root(str(p))
                    self._log('info', f"stockage reconnu à un nouveau point de montage : {redact_text(raw)} -> {redact_text(p)}")
                elif not resolved.get('available', True):
                    raise RuntimeError(str(resolved.get('error') or tr('Stockage configuré indisponible', 'Configured storage unavailable')))
                else:
                    p = Path(str(resolved.get('path') or raw)).expanduser()
        if self.user: self.user.ensure_dir(p)
        else: p.mkdir(parents=True, exist_ok=True)
        self.root = p
        if p != self.default_root:
            self._remember_root(p)
        return p

    def _allowed_roots(self):
        roots = [self.default_root.resolve(), self.legacy_root.resolve(), (self.home / 'Games' / 'GameDeck' / 'Prefixes').resolve(),
                 (self.home / 'Games' / 'GameDeck' / 'Itch').resolve()]
        try:
            p = self._install_root().resolve()
            if p not in roots:
                roots.append(p)
        except Exception:
            pass
        for k in self._known_roots():
            if not self._external_root_online(k):
                continue
            try:
                k = k.resolve()
            except OSError:
                continue
            if k not in roots:
                roots.append(k)
        return roots

    def _managed(self, path):
        """Strictly inside a managed root — never a root itself, never GameDeck's data tree."""
        return not is_gamedeck_data_path(path, self.home) and any(is_within(path, r) for r in self._allowed_roots())

    def _authorized_update_target(self, item):
        if not item.get('update_mode'):
            return None
        raw=str(item.get('update_target_dir') or '').strip()
        gid=str(item.get('update_target_game_id') or '')
        if not raw or not gid:raise RuntimeError(tr('Cible de mise à jour incomplète', 'Incomplete update target'))
        target=Path(raw).expanduser()
        if not target.is_absolute():raise RuntimeError(tr('Cible de mise à jour non absolue', 'Update target is not an absolute path'))
        if self._managed(target):return target
        game=self.library.get(gid)
        external_ok=bool(item.get('adopted_external_update') and game and ((game.get('adopted_shortcut') and game.get('adopted_external')) or game.get('steam_native_link')))
        if not external_ok:
            raise RuntimeError(tr(f'Destination de mise à jour non autorisée : {target}', f'Update destination not allowed: {target}'))
        if game.get('steam_native_link'):
            from .steam_native_install import native_update_target_matches
            if not native_update_target_matches(self.home,game,target):
                raise RuntimeError(tr(f'Destination Steam native non confirmée par appmanifest : {target}', f'Native Steam destination not confirmed by appmanifest: {target}'))
            return target
        if not self._external_root_online(target):
            raise RuntimeError(tr(f'Stockage externe de la cible adopté indisponible : {target}', f'External storage of the adopted target unavailable: {target}'))
        try:
            if target.resolve()!=Path(str(game.get('install_dir') or '')).expanduser().resolve():
                raise RuntimeError(tr(f'Destination adoptée différente du dossier enregistré : {target}', f'Adopted destination differs from the registered folder: {target}'))
            home=self.home.resolve();resolved=target.resolve()
        except OSError as e:raise RuntimeError(redact_text(e))
        from .steam_native import unsafe_install_root
        if resolved in {Path('/'),home,home.parent} or unsafe_install_root(resolved,home) or not resolved.is_dir():
            raise RuntimeError(tr(f'Destination adoptée dangereuse/introuvable : {target}', f'Adopted destination unsafe or not found: {target}'))
        return target

    def install_dir_for(self, raw_id, root=None):
        base = self._install_root(root); return base / safe_install_name(base, raw_id, self.home)  # Never ~/Games/GameDeck

