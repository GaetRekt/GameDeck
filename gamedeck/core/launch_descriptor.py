"""What a game installed by GameDeck is really started with, for another program to read.

SplitDeck (reports and) starts two copies of a game and had to read GameDeck's shell
script to know how one is started: the stored Proton said GE-Proton11-12 while the script ran UMU-Proton-10.0-4,
because the game carries a multiplayer fix that Proton 11 does not start (see `proton_generation`). The choice that is
stored and the choice that is made are two things; this says both, and why they differ.

Read-only: nothing is prepared, written or started. Each value comes from the function the launcher script itself is
written with, so the two cannot say different things. No secret is in it: paths, names, and the fixed variables of
each runner. Whoever reads it should copy neither the prefix nor the identities from one player to another.
"""
import os
import re
from pathlib import Path

CONTRACT = 'gamedeck-launch-descriptor-v1'
WINDOWS = ('wine', 'proton', 'umu')
KEPT_DAYS = 30
_RULE = re.compile(r'[A-Za-z0-9_.-]+=[A-Za-z0-9_,]+')
FIX, LEARNT, FRAMEWORK = 'fix-needs-older-proton', 'learnt-from-earlier-starts', 'dotnet-framework-needs-proton-10'


def _same(a, b):
    return bool(a) and bool(b) and (a == b or os.path.realpath(a) == os.path.realpath(b))


def _compat(steam, game, runner):
    from .proton_generation import framework_stops, library_stops, memory
    compat = getattr(steam, 'compat', None)
    tools = compat.discover() if compat else []
    default = str(tools[0].get('path') or '') if tools else ''
    stored = str(game.get('compat_tool') or '')
    if runner == 'proton':
        effective, asked = str((compat.for_game(game) if compat else stored) or ''), stored or default
    else:       # UMU: '' is UMU's own Proton
        effective, asked = str((compat.for_umu(game) if compat else stored) or ''), stored
    replaced = bool(effective) and not _same(effective, asked)
    return {'stored': stored, 'default': default, 'effective': effective, 'effective_name': Path(effective).name if effective else '',
            'runner_default': runner == 'umu' and not effective, 'replaced': replaced,
            'reason': (FIX if library_stops(game) else FRAMEWORK if framework_stops(game) else LEARNT) if replaced else '', 'learnt': memory(game)}


def _fix(game):
    """What the saved profile of a multiplayer fix adds to the start. Nothing is detected or prepared here."""
    profile = game.get('onlinefix_profile') if isinstance(game.get('onlinefix_profile'), dict) else {}
    managed = bool(profile.get('detected') and profile.get('managed'))
    rules = [str(r).strip() for r in profile.get('dll_overrides') or [] if _RULE.fullmatch(str(r or '').strip())] if managed else []
    try:
        appid = int(profile.get('steam_appid') or 0) if managed else 0
    except (TypeError, ValueError):
        appid = 0
    from .launcher_loader import client_rules; client = client_rules(game)   # the script's own list
    return {'managed': managed, 'steam_appid': appid, 'dll_overrides': rules, 'community_dll_overrides': client}


def _command(steam, runner, exe, effective, arguments):
    from .runners import find_executable
    if runner == 'proton':
        head = [str(Path(effective) / 'proton'), 'run'] if effective else []
    elif runner == 'umu':
        head = [str(find_executable('umu-run', steam.home) or 'umu-run')]
    else:
        head = ['wine'] if runner == 'wine' else []
    return [*head, exe, *arguments] if exe and (head or runner not in WINDOWS) else []


def _environment(steam, game, runner, prefix, effective, fix):
    from .safety import safe_id
    env = {}
    if runner == 'proton':
        env = {'STEAM_COMPAT_DATA_PATH': prefix, 'STEAM_COMPAT_CLIENT_INSTALL_PATH': str(steam.home / '.steam/root')}
    elif runner in ('umu', 'wine'):
        env = {'WINEPREFIX': prefix}
        if runner == 'umu':
            env['GAMEID'] = str(game.get('umu_gameid') or f"gamedeck-{safe_id(game.get('id', 'game'))}")
            if game.get('store'):
                env['STORE'] = str(game.get('store'))
            if effective:
                env['PROTONPATH'] = effective
    if runner in WINDOWS and fix['steam_appid']:
        env.update(SteamAppId=str(fix['steam_appid']), SteamGameId=str(fix['steam_appid']))
    return env


def _steam_side(game):
    """When Steam starts the game by something else than GameDeck's launcher script: an adopted shortcut keeps the
    player's own target and tool; a release that ships its Steam recipe is started by the release's own script."""
    recipe = {}
    try:
        from .linuxrulez_steam_recipe import detect_linuxrulez_steam_recipe
        found = detect_linuxrulez_steam_recipe(game)
        if found.get('detected'):
            recipe = {key: str(found.get(key) or '') for key in ('executable', 'start_dir', 'launch_options', 'compat_display_name', 'source')}
    except Exception:
        recipe = {}
    adopted = bool(game.get('adopted_shortcut')) or game.get('launch_backend') == 'steam-shortcut'
    return {'adopted_shortcut': adopted, 'recipe': recipe, 'by_gamedeck_script': not adopted and not recipe}


def _rules(steam):
    """What every launcher GameDeck writes adds around the game (`wrapper_rules`), for who starts the game otherwise.
    A game started without them opened its web pages in a terminal."""
    from . import stray_gamepad
    from .game_web_pages import FOLDER, QUIET
    try:
        present = {stray_gamepad.STRAY, stray_gamepad.STEAM_PAD} <= stray_gamepad._devices(stray_gamepad.SYS_INPUT)
    except Exception:
        present = False
    return {'web_pages': {'program': 'xdg-open', 'path_first': str(steam.home / FOLDER), 'not_opened': list(QUIET)},
            'stray_gamepad': {'variable': stray_gamepad.HINT, 'ignored': stray_gamepad.ENTRY, 'in_force_now': bool(present)}}


def describe(steam, game):
    """The descriptor of one library game; ``steam`` is the Steam integration that writes its launcher."""
    from . import windows_deps, launch_descriptor_notes as notes
    from .launch_data import arguments as game_arguments   # launch_data.of's arguments, then the Unreal language
    from .package_origin import descriptor as origin
    runner = str(game.get('runner') or 'native')
    exe = str(game.get('executable') or '')
    windows = runner in WINDOWS
    compat = _compat(steam, game, runner) if runner in ('proton', 'umu') else None
    effective = compat['effective'] if compat else ''
    prefix = str(game.get('prefix') or steam._prefix(game, runner)) if windows else ''
    arguments = [str(a) for a in game_arguments(game)]
    plan = game.get('launch_modes') if isinstance(game.get('launch_modes'), dict) else None
    modes = [{'id': str(m.get('id') or ''), 'arguments': [str(a) for a in m.get('arguments') or []]}
             for m in (plan or {}).get('modes') or [] if isinstance(m, dict)]
    fix = _fix(game) if windows else {'managed': False, 'steam_appid': 0, 'dll_overrides': [], 'community_dll_overrides': []}
    name = steam._name(game)
    script = steam.launcher_dir / f'{name}.sh'
    marker = windows_deps.read_marker(steam.home, game.get('id')) if windows else {}
    return {
        'contract': CONTRACT, 'game_id': str(game.get('id') or ''), 'title': str(game.get('title') or ''), 'runner': runner,
        'executable': exe, 'executable_exists': bool(exe) and Path(exe).is_file(), 'working_dir': str(Path(exe).parent) if exe else '',
        'install_dir': str(game.get('install_dir') or ''), 'arguments': arguments, 'command': _command(steam, runner, exe, effective, arguments),
        'mode_choice': game.get('launch_modes') is not None, 'modes': modes,
        'compat_tool': compat, 'prefix': prefix, 'environment': _environment(steam, game, runner, prefix, effective, fix),
        'environment_kept_when_set': ['STEAM_COMPAT_CLIENT_INSTALL_PATH', 'SteamGameId'] if windows else [],
        'fix': fix,
        'prerequisites': {'automatic': bool(steam._windows_deps_auto()) if windows else False,
                          'applied_signature': str(marker.get('signature') or ''), 'failed': [str(n) for n in marker.get('failed') or []][:32]},
        'launcher': {'script': str(script), 'exists': script.is_file(),
                     'plan': str(steam.launcher_dir / f'{name}.plan.json') if windows else '',
                     'trace': notes.launcher_trace(script, steam._runtime_key(game))},   #
        'account_step': notes.account_step(exe, game.get('install_dir'), notes.asked_hosts(steam.home / 'Games/GameDeck/Runtime' / f'web-asked-{steam._runtime_key(game)}.log')),   #
        'eos_auth_wrapper': notes.eos_auth_wrapper(game) if windows else False,   #
        **origin(game),   # The edition its files make
        'steam_shortcut_appid': int(game.get('steam_appid') or 0), 'steam_start': _steam_side(game), 'launcher_rules': _rules(steam),
        'last_start': steam.launch_result(game, KEPT_DAYS * 86400),
        'stop_request_file': str(__import__('gamedeck.core.stop_request', fromlist=['path']).path(steam.home, steam._runtime_key(game))),
    }
