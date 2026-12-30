"""Privilege/session/runner construction for the public Launcher facade."""
import os
import shutil
from pathlib import Path

from .safety import safe_id
from .i18n import tr


class LaunchRuntimeMixin:
    def _target_ids(self):
        if self.user is not None:
            return self.user.uid, self.user.gid
        try:
            st = self.home.stat()
            return st.st_uid, st.st_gid
        except OSError:
            return os.getuid(), os.getgid()

    def _drop_privileges(self):
        uid, gid = self._target_ids()
        return os.geteuid() == 0 and uid != 0, uid, gid

    def _warn_if_root_launch(self, uid):
        """If the backend is root but the target uid is also root (DECKY_USER_HOME
        owned by root — a misconfigured install), the game/Wine would run as root (R5 violation).
        Surface it loudly instead of launching silently as root; do not refuse (that would block
        every launch and break the historical root test contract)."""
        if os.geteuid() == 0 and uid == 0:
            self._log('warning', '⚠ lancement en root : le home Decky appartient à root — le jeu/Wine '
                                 's’exécute avec les privilèges root. Vérifie la propriété de DECKY_USER_HOME.')

    def _own(self, path, uid, gid):
        if self.user is not None:
            self.user.own(path)
            return
        if os.geteuid() == 0:
            try:
                os.chown(path, uid, gid, follow_symlinks=False)
            except (OSError, TypeError):
                pass

    def _mkdir(self, path, uid, gid):
        path = Path(path)
        if self.user is not None:
            self.user.ensure_dir(path)
            return
        path.mkdir(parents=True, exist_ok=True)

    def _base_env(self, uid):
        from .process_env import launch_base_env  # No PyInstaller loader/root identity leak
        return launch_base_env(self.user, uid)

    def _steam_env(self, uid):
        from .steam_session_env import session_keys   # The Steam client's own session, not any process naming Steam
        env = self._base_env(uid)
        env.update(session_keys(uid, self.SESSION_KEYS))
        env.setdefault('XDG_RUNTIME_DIR', f'/run/user/{uid}')
        return env

    def prefix_dir(self, game, kind):
        if game.get('prefix'):
            prefix=Path(game['prefix'])
            if not prefix.is_absolute() or prefix in {Path('/'),self.home}:raise ValueError(tr('Préfixe existant invalide', 'Invalid existing prefix'))
            return prefix
        return self.home / 'Games/GameDeck/Prefixes' / safe_id(game.get('id', 'game')) / kind

    def _command(self, game, env, uid, gid):
        # Resolve the seam through the public facade so historical monkeypatches of
        # gamedeck.core.launch.find_executable continue to affect the implementation.
        from . import launch as facade
        from .wrapper_rules import rules_env;rules_env(env,self.home,self._log,lambda path:self._mkdir(path,uid,gid),self.user)

        exe = game.get('executable')
        runner = game.get('runner', 'native')
        if runner == 'wine':
            binary = shutil.which('wine')
            if not binary:
                raise RuntimeError('Wine not installed')
            env['WINEPREFIX'] = game.get('prefix') or str(self.prefix_dir(game, 'wine'))
            self._mkdir(env['WINEPREFIX'], uid, gid)
            return [binary, 'msiexec', '/i', exe] if game.get('installer_msi') else [binary, exe]
        if runner == 'umu':
            umu = facade.find_executable('umu-run', self.home)
            if not umu:
                raise RuntimeError('umu-run not installed')
            env['WINEPREFIX'] = game.get('prefix') or str(self.prefix_dir(game, 'umu'))
            self._mkdir(env['WINEPREFIX'], uid, gid)
            env['GAMEID'] = str(game.get('umu_gameid') or f"gamedeck-{safe_id(game.get('id','game'))}")
            if game.get('store'):
                env['STORE'] = str(game.get('store'))
            umu_tool = self.compat.for_umu(game) if self.compat else game.get('compat_tool')
            if umu_tool:env['PROTONPATH'] = str(umu_tool)
            return [umu, 'msiexec', '/i', exe] if game.get('installer_msi') else [umu, exe]
        if runner == 'proton':
            tool = self.compat.for_game(game) if self.compat else game.get('compat_tool')
            if not tool:
                raise RuntimeError('No Proton compatibility tool selected')
            proton = Path(tool) / 'proton'
            if not proton.is_file():
                raise RuntimeError('Selected compatibility tool has no proton launcher')
            env['STEAM_COMPAT_DATA_PATH'] = str(self.prefix_dir(game, 'proton'))
            self._mkdir(env['STEAM_COMPAT_DATA_PATH'], uid, gid)
            env.setdefault('STEAM_COMPAT_CLIENT_INSTALL_PATH', str(self.home / '.steam/root'))
            return [str(proton), 'run', 'msiexec', '/i', exe] if game.get('installer_msi') else [str(proton), 'run', exe]
        from .native_input_priority import prepare_native_input
        prepare_native_input(game,env,self._log)
        return [exe]

    def _sandbox_installer(self, cmd, game, env, uid, gid, prepared=None):
        from . import launch as facade

        if not game.get('sandbox_installer'):
            return cmd, False
        bwrap = (prepared or {}).get('bwrap') or facade.find_executable('bwrap', self.home)
        if not bwrap:
            self._log('warning', 'Bubblewrap absent : installeur Windows lancé sans sandbox supplémentaire')
            return cmd, False
        writable = []
        for path in (self.home / 'Games/GameDeck', self.home / '.cache'):
            try:
                self._mkdir(path, uid, gid)
                writable.append(Path(path))
            except Exception:
                pass
        runtime = Path(str(env.get('XDG_RUNTIME_DIR') or '')) if env.get('XDG_RUNTIME_DIR') else None
        if runtime and runtime.is_dir():
            writable.append(runtime)
        for raw in (
            game.get('install_dir'), env.get('WINEPREFIX'), env.get('STEAM_COMPAT_DATA_PATH'),
            str(self.home / '.local/share/umu'),
        ):
            if not raw:
                continue
            path = Path(str(raw))
            try:
                if not path.exists():
                    self._mkdir(path, uid, gid)
                if path.is_dir():
                    writable.append(path)
            except Exception:
                pass
        if game.get('installer_private_display'):
            from .installer_display import display_command
            cmd = display_command(cmd, self.home, game.get('executable') or '',runtime=(prepared or {}).get('display'))
        wrapped = [
            str(bwrap), '--die-with-parent', '--new-session', '--unshare-pid', '--unshare-ipc',
            '--unshare-uts', '--unshare-net', '--ro-bind', '/', '/', '--dev-bind', '/dev', '/dev',
            '--proc', '/proc',
            *(['--tmpfs', '/tmp'] if game.get('installer_private_display') else ['--bind', '/tmp', '/tmp']),
        ]
        if game.get('installer_private_display'):
            from .xvfb_runtime import bindings
            wrapped.extend(bindings((prepared or {}).get('display') or {}))
        seen = set()
        for path in writable:
            raw = str(path)
            if raw in seen:
                continue
            seen.add(raw)
            wrapped.extend(['--bind', raw, raw])
        wrapped.extend(['--', *map(str, cmd)])
        return wrapped, True
