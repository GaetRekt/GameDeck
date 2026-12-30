import os
import shutil
import subprocess
import time
from pathlib import Path

from .safety import safe_id
from .runners import find_executable
from .installation_presence import external_path_available
from .redaction import redact_text
from .launch_runtime import LaunchRuntimeMixin
from .launch_installer import LaunchInstallerMixin
from .launch_tracking import LaunchTrackingMixin
from .process_session import run_session_bounded
from .launch_script_parts import same_as_script
from .i18n import tr


class Launcher(LaunchTrackingMixin, LaunchInstallerMixin, LaunchRuntimeMixin):
    SESSION_KEYS = ('DISPLAY', 'WAYLAND_DISPLAY', 'XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS', 'XDG_SESSION_TYPE',
                    'XDG_CURRENT_DESKTOP', 'DESKTOP_SESSION', 'STEAM_RUNTIME', 'STEAM_COMPAT_CLIENT_INSTALL_PATH',
                    'PULSE_SERVER', 'PIPEWIRE_RUNTIME_DIR', 'XAUTHORITY')

    def __init__(self, home, logs=None, compat=None, user_context=None):
        self.home = Path(home)
        self.logs = logs
        self.compat = compat
        self.user = user_context
        self.last = {}
        self._init_launch_tracking()

    def _log(self, level, msg):
        if self.logs:
            self.logs.add(level, msg)

    def launch(self, game):
        if not game:
            return {'ok': False, 'error': 'Game not found'}
        if game.get('launch_modes') is not None:
            return {'ok': False, 'requires_steam': True, 'error': tr('Utiliser le raccourci Steam pour choisir le mode de lancement.', 'Use the Steam shortcut to choose the launch mode.')}
        exe = game.get('executable')
        for raw in (exe,game.get('install_dir'),game.get('prefix'),game.get('compat_tool')):
            if raw and not external_path_available(raw,self.home):return {'ok':False,'error':tr(f'Volume externe indisponible : {raw}', f'External volume unavailable: {raw}'),'storage_offline':True}
        if not exe or not Path(exe).is_file():
            return {'ok': False, 'error': 'Executable not found'}
        drop, uid, gid = self._drop_privileges()
        self._warn_if_root_launch(uid)
        env = self._steam_env(uid)
        try:
            from .onlinefix_compat import apply_onlinefix_launch
            onlinefix_profile=apply_onlinefix_launch(game,env,self.logs)
        except Exception as ex:
            onlinefix_profile={'detected':False,'error':redact_text(ex)}
            self._log('warning',f'Online-Fix launch profile: {redact_text(ex)}')
        if drop:
            env['HOME'] = str(self.home)
            env.pop('SUDO_USER', None)
        cwd = str(Path(exe).parent)
        runner = game.get('runner', 'native')
        gid_key = game.get('id', '')
        try:
            cmd = same_as_script(game, env, self._command(game, env, uid, gid))   # arguments and rules of the Steam script
            cmd, sandboxed = self._sandbox_installer(cmd, game, env, uid, gid)
            logdir = self.home / 'Games/GameDeck/Logs'
            self._mkdir(logdir, uid, gid)
            logfile = logdir / f"{safe_id(game.get('id', 'game'))}.launch.log"
            kwargs = {}
            if drop:
                try:
                    groups = os.getgrouplist(self.home.owner(), gid)
                except (KeyError, OSError):
                    groups = [gid]
                kwargs.update(user=uid, group=gid, extra_groups=groups)
            opener = self.user.open_binary(logfile, append=True, mode=0o600) if self.user else open(logfile, 'ab', buffering=0)
            with opener as out:
                self._own(logfile, uid, gid)
                p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                     start_new_session=True, close_fds=True, **kwargs)
            time.sleep(.15)
            rc = p.poll()
            result = {'ok': rc is None or rc == 0, 'pid': p.pid, 'runner': runner, 'log': str(logfile), 'exit_code': rc, 'command': cmd[0], 'sandboxed': bool(sandboxed),
                      'onlinefix': {k:onlinefix_profile.get(k) for k in ('detected','managed','variant','requires_steam','preconfigured_source','multiplayer_ready','missing_runtime','steam_appid','steam_appid_source','requires_account','multiplayer_blocker')} if onlinefix_profile.get('detected') else {'detected':False}}
            if rc not in (None, 0):
                result['error'] = f'Process exited immediately ({rc}) — voir {logfile}'
            self._remember_launch(gid_key, result, p)
            self._log('info', f"launch {gid_key}: {result}")
            return result
        except Exception as e:
            result = {'ok': False, 'error': redact_text(e), 'runner': runner}
            self._remember_launch(gid_key, result)
            self._log('error', f"launch {gid_key}: {e}")
            return result

    def run_prerequisite(self, game, exe, args, msi=False, timeout=900):
        """Run one bundled Windows installer in the game's own runner/prefix and wait.

        Same runner, prefix and session environment as the game (so the components land
        where the game will look for them); output goes to the game's launch log."""
        if not game or game.get('runner') not in {'wine', 'proton', 'umu'}:
            return {'ok': False, 'error': tr('Jeu non Windows : rien à installer', 'Not a Windows game: nothing to install')}
        for raw in (exe,game.get('install_dir'),game.get('prefix'),game.get('compat_tool')):
            if raw and not external_path_available(raw,self.home):return {'ok':False,'error':tr(f'Volume externe indisponible : {raw}', f'External volume unavailable: {raw}'),'storage_offline':True}
        if not Path(str(exe)).is_file():
            return {'ok': False, 'error': tr(f'Installeur introuvable : {exe}', f'Installer not found: {exe}')}
        drop, uid, gid = self._drop_privileges()
        self._warn_if_root_launch(uid)
        env = self._steam_env(uid)
        try:
            from .onlinefix_compat import apply_onlinefix_launch
            onlinefix_profile=apply_onlinefix_launch(game,env,self.logs)
        except Exception as ex:
            onlinefix_profile={'detected':False,'error':redact_text(ex)}
            self._log('warning',f'Online-Fix launch profile: {redact_text(ex)}')
        if drop:
            env['HOME'] = str(self.home)
            env.pop('SUDO_USER', None)
        # Never let a prerequisite pop a Wine GUI error dialog that nobody can close.
        env['WINEDEBUG'] = env.get('WINEDEBUG', '-all')
        env['WINEDLLOVERRIDES'] = env.get('WINEDLLOVERRIDES', 'winemenubuilder.exe=d')
        try:
            cmd = self._command({**game, 'executable': str(exe), 'installer_msi': bool(msi)}, env, uid, gid) + [str(a) for a in args]
            logdir = self.home / 'Games/GameDeck/Logs'
            self._mkdir(logdir, uid, gid)
            logfile = logdir / f"{safe_id(game.get('id', 'game'))}.launch.log"
            kwargs = {}
            if drop:
                try:
                    groups = os.getgrouplist(self.home.owner(), gid)
                except (KeyError, OSError):
                    groups = [gid]
                kwargs.update(user=uid, group=gid, extra_groups=groups)
            opener = self.user.open_binary(logfile, append=True, mode=0o600) if self.user else open(logfile, 'ab', buffering=0)
            with opener as out:
                self._own(logfile, uid, gid)
                out.write(f"\n--- GameDeck prerequisite: {Path(str(exe)).name} {' '.join(args)}\n".encode())
                r = run_session_bounded(cmd, timeout, cwd=str(Path(str(exe)).parent), env=env, stdin=subprocess.DEVNULL,
                                              stdout=out, stderr=subprocess.STDOUT, **kwargs)
            # 3010 = success, reboot required (meaningless under Wine); 1638 = newer already
            # installed; 5100 = VC++ "newer version present". Wine/Proton hand the Windows
            # exit code to Linux truncated to 8 bits (3010 -> 194, 1638 -> 102, 5100 -> 236).
            ok_codes = {0, 1638, 3010, 5100}
            ok = r.returncode in ok_codes or r.returncode in {c & 0xFF for c in ok_codes}
            return {'ok': ok, 'exit_code': r.returncode, **({} if ok else {'error': f'code {r.returncode}'})}
        except subprocess.TimeoutExpired:
            return {'ok': False, 'error': tr(f'délai dépassé ({timeout // 60} min)', f'time limit reached ({timeout // 60} min)')}
        except Exception as e:
            return {'ok': False, 'error': redact_text(e)}
