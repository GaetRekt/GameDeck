"""Execution-as-user policy for the root-aware GameDeck backend."""
import os
import shutil
import subprocess
from .i18n import tr


class UserExecMixin:
    @staticmethod
    def _clean_loader_env(env):
        """Do not leak Decky/PyInstaller private libraries into host binaries.

        PyInstaller temporarily prepends ``/tmp/_MEI…`` to LD_LIBRARY_PATH. If that
        reaches /usr/bin/7z, flatpak, curl… they may load GameDeck's bundled libstdc++/
        OpenSSL instead of the distribution ABI. Restore LD_LIBRARY_PATH_ORIG when
        available, otherwise only strip _MEI path components; preserve user paths.
        """
        env = dict(env)
        original = env.get('LD_LIBRARY_PATH_ORIG')
        if original is not None:
            if original: env['LD_LIBRARY_PATH'] = original
            else: env.pop('LD_LIBRARY_PATH', None)
        else:
            raw = str(env.get('LD_LIBRARY_PATH') or '')
            if raw:
                kept = [p for p in raw.split(':') if p and '/_MEI' not in p and not os.path.basename(p).startswith('_MEI')]
                if kept: env['LD_LIBRARY_PATH'] = ':'.join(kept)
                else: env.pop('LD_LIBRARY_PATH', None)
        preload = str(env.get('LD_PRELOAD') or '')
        if '/_MEI' in preload: env.pop('LD_PRELOAD', None)
        return env

    def env(self, base=None):
        env = self._clean_loader_env(base or os.environ)
        env['HOME'] = str(self.home)
        env['USER'] = self.user
        env['LOGNAME'] = self.user
        env['XDG_RUNTIME_DIR'] = str(self.runtime)
        env['XDG_CONFIG_HOME'] = str(self.home / '.config')
        env['XDG_DATA_HOME'] = str(self.home / '.local/share')
        env['XDG_CACHE_HOME'] = str(self.home / '.cache')
        bus = self.runtime / 'bus'
        if bus.exists():
            env['DBUS_SESSION_BUS_ADDRESS'] = f'unix:path={bus}'
        else:
            env.pop('DBUS_SESSION_BUS_ADDRESS', None)
        return env

    def command(self, cmd, *, env=None):
        """Return a command that executes as the Decky user when backend is root."""
        cmd = [str(x) for x in cmd]
        if not self.privileged:
            return cmd
        runuser = shutil.which('runuser')
        if not runuser:
            raise RuntimeError(tr('runuser introuvable : impossible de redescendre vers l’utilisateur Decky', 'runuser not found: cannot drop back to the Decky user'))
        effective = self.env(env)
        exported = [f'{key}={effective[key]}' for key in (
            'HOME', 'USER', 'LOGNAME', 'XDG_RUNTIME_DIR',
            'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME',
        )]
        if effective.get('DBUS_SESSION_BUS_ADDRESS'):
            exported.append('DBUS_SESSION_BUS_ADDRESS=' + effective['DBUS_SESSION_BUS_ADDRESS'])
        if effective.get('LD_LIBRARY_PATH'):
            exported.append('LD_LIBRARY_PATH=' + effective['LD_LIBRARY_PATH'])
        # Some call sites use self.user.command(...) and spawn it themselves instead of
        # passing self.user.env(...). Explicitly clear PyInstaller loader variables in
        # the runuser child so system tools never inherit /tmp/_MEI libraries.
        return [runuser, '-u', self.user, '--', 'env', '-u', 'LD_PRELOAD', '-u', 'LD_LIBRARY_PATH',
                '-u', 'LD_LIBRARY_PATH_ORIG', *exported, *cmd]

    def run(self, cmd, **kwargs):
        kwargs.setdefault('env', self.env(kwargs.pop('env', None)))
        return subprocess.run(self.command(cmd, env=kwargs['env']), **kwargs)

    def popen(self, cmd, **kwargs):
        kwargs.setdefault('env', self.env(kwargs.pop('env', None)))
        return subprocess.Popen(self.command(cmd, env=kwargs['env']), **kwargs)
