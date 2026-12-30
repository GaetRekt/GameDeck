"""Clean environments for processes started by the (root) Decky backend.

Decky's frozen PluginLoader prepends ``/tmp/_MEI…`` to ``LD_LIBRARY_PATH`` and exports
``USER=root`` for root plugins. An earlier version cleaned that only on the ``runuser`` paths:

* games, Windows installers and prerequisites started by :class:`Launcher` copied
  ``os.environ`` verbatim, so Wine/Proton/setup.exe could load Decky's bundled
  libstdc++/OpenSSL/zlib and saw ``USER/LOGNAME=root`` (Wine profile ``users/root``);
* root-side host tools (``systemctl``/``systemd-run`` for the Decky reload, ``curl``
  fallbacks) inherited the same private loader path.
"""
import os

# Root/loader variables that must never reach a game or a Windows installer.
ROOT_ONLY_ENV = ('SUDO_USER', 'SUDO_UID', 'SUDO_GID', 'SUDO_COMMAND', 'MAIL', 'LD_PRELOAD')


def host_env(base=None):
    """Environment for host binaries run by the backend itself (systemctl, curl…)."""
    from .user_exec import UserExecMixin
    return UserExecMixin._clean_loader_env(os.environ if base is None else base)


def launch_base_env(user_context, uid):
    """Base environment for a game/installer process that will run as ``uid``."""
    env = user_context.env(os.environ) if user_context is not None else host_env()
    for key in ROOT_ONLY_ENV:
        env.pop(key, None)
    if os.geteuid() == 0 and uid != 0:
        try:
            import pwd
            name = pwd.getpwuid(int(uid)).pw_name
        except (KeyError, ValueError, TypeError):
            name = ''
        if name:
            env['USER'] = env['LOGNAME'] = name
    return env


__all__ = ['ROOT_ONLY_ENV', 'host_env', 'launch_base_env']
