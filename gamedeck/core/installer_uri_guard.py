"""Keep external websites out of the private silent-installer environment."""
import os
from pathlib import Path
import shlex
import shutil

from .inno_components import component_policy


def installation_environment(env, temporary, reviewed_setup):
    # Keep the existing private-X contract; never inherit the host Wayland socket.
    env = {key: value for key, value in env.items() if key not in {'WAYLAND_DISPLAY', 'WAYLAND_SOCKET'}}
    profile = component_policy(reviewed_setup) if reviewed_setup else None
    if profile and profile.get('disable_xalia') is True:
        env['PROTON_USE_XALIA'] = '0'
        print('Inno : interface privée du setup relu sans overlay Xalia', flush=True)
    # This is a convenience guard, not a security boundary. Wine's native browser
    # handler uses PATH on the tested Proton; explicit paths can bypass this shim.
    folder = Path(temporary) / 'uri-tools'
    folder.mkdir(mode=0o700)
    # Installed only in this child PATH, never in the user's bin or Wine registry.
    for name in ('xdg-open', 'xdg-email', 'gio', 'sensible-browser', 'x-www-browser'):
        original = shutil.which(name, path=env.get('PATH', os.defpath))
        handler = folder / name
        fallback = 'exec ' + shlex.quote(original) + ' "$@"\n' if original else 'exit 127\n'
        local_only = ('if [ \"$1\" != open ]; then\n' + fallback + 'fi\n') if name == 'gio' else ''
        handler.write_text('#!/bin/sh\n' + local_only +
            'for uri do\ncase "$uri" in\n'
            '  [hH][tT][tT][pP]://*|[hH][tT][tT][pP][sS]://*|[mM][aA][iI][lL][tT][oO]:*)\n'
            '    printf "%s\\n" "Inno : lien web facultatif non ouvert dans Steam"\n'
            '    exit 0;;\nesac\ndone\n' + fallback)
        handler.chmod(0o700)
    return dict(env, PATH=str(folder) + os.pathsep + env.get('PATH', os.defpath))
