"""A winetricks verb run in a game's own prefix, with the Wine of the Proton that starts the game.

Recipe checked on a console (Phasmophobia, UMU-Proton 10): `WINEPREFIX` = the game's prefix,
`WINE`/`WINESERVER` and `PATH` from the tool's `files/bin`, `WINEDEBUG=-all`, `LC_ALL=C`, `winetricks --unattended
dotnet48` — about ten minutes per prefix, Microsoft's installers checked by winetricks against their SHA-256 and kept in
`~/.cache/winetricks` for the next prefix. GE-Proton, UMU-Proton and CachyOS's Proton ship their own winetricks
(`protonfixes/winetricks`): that one is used, nothing is downloaded or installed for the tool itself. A Valve Proton
has none: winetricks of another tool, or of the system, is taken then.

The prefix is created first when the game has never been started (`wineboot -u` through the game's own command). A
verb already in the prefix is skipped by winetricks itself. Nothing here is fatal to the game: the caller records the
failure and the launch goes on, as for the other components.
"""
import re
import shutil
import subprocess
from pathlib import Path

from .dotnet_framework import VERB, prefix_has_framework
from .installation_presence import external_path_available
from .process_session import run_session_bounded
from .safety import safe_id
from .redaction import redact_text
from .i18n import tr

TIMEOUT = 40 * 60
TOOL_DIRS = ('.steam/root/compatibilitytools.d', '.local/share/Steam/compatibilitytools.d')


def _tool_dir(launcher, game):
    runner = game.get('runner')
    tool = (launcher.compat.for_game(game) if runner == 'proton' else launcher.compat.for_umu(game)) if launcher.compat else game.get('compat_tool')
    tool = str(tool or '')
    if tool and Path(tool).is_dir():
        return Path(tool)
    for base in TOOL_DIRS:
        folder = launcher.home / base
        if tool and (folder / tool).is_dir():
            return folder / tool
    if runner == 'umu':                                   # umu's default tool: the newest UMU-Proton it keeps
        found = sorted((path for base in TOOL_DIRS for path in (launcher.home / base).glob('UMU-Proton-*') if path.is_dir()), key=lambda p: p.name)
        return found[-1] if found else None
    return None


def winetricks_script(launcher, tool):
    """The tool's own winetricks, else another tool's, else the system's."""
    candidates = [tool / 'protonfixes/winetricks'] if tool else []
    for base in TOOL_DIRS:
        candidates += sorted((launcher.home / base).glob('*/protonfixes/winetricks'), reverse=True)
    for path in candidates:
        if path.is_file() and not path.is_symlink():
            return str(path)
    return shutil.which('winetricks')


def wine_of(tool):
    for name in ('files', 'dist'):
        folder = tool / name / 'bin'
        if (folder / 'wine').is_file() and (folder / 'wineserver').is_file():
            return folder
    return None


def made_with(pfx):
    """The generation of the Proton that made the prefix (its `version` file, beside `pfx`), 0 when unknown."""
    from .proton_generation import generation
    for path in (Path(pfx).parent / 'version', Path(pfx) / 'version'):
        try:
            if path.is_file() and not path.is_symlink():
                text = path.read_text(encoding='utf-8', errors='replace')[:120].strip()
                plain = re.match(r'(\d{1,2})\.\d', text)        # « 11.0-100 »: what Proton writes for itself
                return int(plain.group(1)) if plain else generation({'name': text})
        except OSError:
            pass
    return 0


def run_verb(launcher, game, verb, timeout=TIMEOUT):
    runner = game.get('runner')
    if runner not in {'wine', 'proton', 'umu'}:
        return {'ok': False, 'error': tr('Jeu non Windows : rien à installer', 'Not a Windows game: nothing to install')}
    for raw in (game.get('install_dir'), game.get('prefix'), game.get('compat_tool')):
        if raw and not external_path_available(raw, launcher.home):
            return {'ok': False, 'error': tr(f'Volume externe indisponible : {raw}', f'External volume unavailable: {raw}'), 'storage_offline': True}
    drop, uid, gid = launcher._drop_privileges()
    env = launcher._steam_env(uid)
    if drop:
        env['HOME'] = str(launcher.home)
        env.pop('SUDO_USER', None)
    env['WINEDEBUG'], env['WINEDLLOVERRIDES'] = '-all', 'winemenubuilder.exe=d'
    kwargs = {}
    if drop:
        import os
        try:
            groups = os.getgrouplist(launcher.home.owner(), gid)
        except (KeyError, OSError):
            groups = [gid]
        kwargs.update(user=uid, group=gid, extra_groups=groups)
    logfile = launcher.home / 'Games/GameDeck/Logs' / f"{safe_id(game.get('id', 'game'))}.launch.log"
    try:
        boot = launcher._command({**game, 'executable': 'wineboot', 'installer_msi': False}, env, uid, gid) + ['-u']
        if runner == 'proton':
            pfx = Path(env['STEAM_COMPAT_DATA_PATH']) / 'pfx'
        else:
            pfx = Path(env['WINEPREFIX'])
        if runner == 'wine':
            bindir, tool = Path(str(shutil.which('wine') or '/usr/bin/wine')).parent, None
        else:
            tool = _tool_dir(launcher, game)
            bindir = wine_of(tool) if tool else None
        script, bash = (winetricks_script(launcher, tool), shutil.which('bash'))
        if not bindir or not script or not bash:
            return {'ok': False, 'error': tr('winetricks ou Wine du Proton introuvable', 'winetricks or Proton’s Wine not found')}
        launcher._mkdir(logfile.parent, uid, gid)
        opener = launcher.user.open_binary(logfile, append=True, mode=0o600) if launcher.user else open(logfile, 'ab', buffering=0)
        with opener as out:
            launcher._own(logfile, uid, gid)
            if not (pfx / 'system.reg').is_file():
                out.write(b'\n--- GameDeck prerequisite: prefix created (wineboot -u)\n')
                run_session_bounded(boot, 300, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, **kwargs)
            if not (pfx / 'system.reg').is_file():
                return {'ok': False, 'error': tr('préfixe non créé', 'prefix not created')}
            if verb == VERB and prefix_has_framework(pfx):
                return {'ok': True, 'exit_code': 0, 'already': True}
            made_by = made_with(pfx)
            if verb == VERB and made_by > 10:
                return {'ok': False, 'error': tr(f'préfixe créé par Proton {made_by} : .NET Framework 4.8 ne s’y installe pas', f'prefix created by Proton {made_by}: .NET Framework 4.8 does not install in it')}
            tricks = {key: value for key, value in env.items() if not key.startswith(('STEAM_COMPAT_', 'PROTON', 'GAMEID', 'UMU_'))}
            tricks.update({'WINEPREFIX': str(pfx), 'WINE': str(bindir / 'wine'), 'WINESERVER': str(bindir / 'wineserver'),
                           'PATH': f"{bindir}:{env.get('PATH') or '/usr/bin:/bin'}", 'LC_ALL': 'C',
                           'WINETRICKS_LATEST_VERSION_CHECK': 'disabled', 'WINETRICKS_SUPER_QUIET': '1'})
            out.write(f'\n--- GameDeck prerequisite: winetricks --unattended {verb}\n'.encode())
            r = run_session_bounded([bash, script, '--unattended', verb], timeout, cwd=str(pfx), env=tricks, stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=subprocess.STDOUT, **kwargs)
        return {'ok': r.returncode == 0, 'exit_code': r.returncode, **({} if r.returncode == 0 else {'error': f'code {r.returncode}'})}
    except subprocess.TimeoutExpired:
        return {'ok': False, 'error': tr(f'délai dépassé ({timeout // 60} min)', f'time limit reached ({timeout // 60} min)')}
    except Exception as exc:  # noqa: BLE001 — never fatal to the game
        return {'ok': False, 'error': redact_text(exc)}


def run_item(launcher, game, it):
    """One prerequisite item: a bundled installer, or a winetricks verb (`dotnet_framework.item`)."""
    if it.get('verb'):
        return run_verb(launcher, game, it['verb'])
    return launcher.run_prerequisite(game, it['path'], it['args'], msi=it['msi'])
