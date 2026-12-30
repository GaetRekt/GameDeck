"""One Steam shortcut, explicit choice, then a statically generated runner branch."""
import json
import os
from pathlib import Path
import shlex
from . import launch_mode_client
from .launch_modes import LaunchModeError, mode_options, resolve_mode
from .user_io import safe_atomic_write
from .runners import find_executable


def render_mode_wrapper(steam, game, dependency_plan):
    plan = game.get('launch_modes')
    options = mode_options(game, plan)  # Invalid/missing files must never silently launch Solo.
    if len(options['modes']) < 2:
        raise LaunchModeError('multiple_modes_unavailable')
    fields = ('id', 'catalog_id', 'catalog_provider', 'catalog_source_id', 'install_dir', 'runner', 'prefix', 'compat_tool')
    public_game = {key: game.get(key) for key in fields}
    if game.get('source_identity') is not None:
        public_game['source_identity'] = {key: game['source_identity'].get(key) for key in ('state', 'configured_origin', 'published_source_id')}
    data = json.dumps({'schema': 1, 'game': public_game, 'plan': plan}, ensure_ascii=False, separators=(',', ':')).encode('utf-8','backslashreplace')
    if len(data) > 65536:raise LaunchModeError('invalid_user_plan')
    path = steam.launcher_dir / (steam._name(game)+'.modes.json')
    safe_atomic_write(path, data, 0o600, ctx=steam.user)
    python = find_executable('python3', steam.home)
    if not python:raise LaunchModeError('mode_service_unavailable')
    runtime = steam.user.runtime if steam.user else Path(f'/run/user/{os.geteuid()}')
    service = getattr(steam, 'launch_modes', None)
    if service is not None:runtime = service.runtime
    helper = Path(launch_mode_client.__file__)
    command = [python, '-I', str(helper), '--plan', str(path), '--revision', options['revision'], '--runtime', str(runtime)]
    lines = ['# Ask before any game/prerequisite process or telemetry starts.', 'GD_MODE_STATUS=0',
             'GD_MODE="$('+' '.join(shlex.quote(part) for part in command)+')" || GD_MODE_STATUS=$?',
             '[ "$GD_MODE_STATUS" -ne 130 ] || exit 0', '[ "$GD_MODE_STATUS" -eq 0 ] || exit "$GD_MODE_STATUS"',
             'case "$GD_MODE" in']
    for row in plan['modes']:
        variant = resolve_mode(game, plan, row['id'], options['revision'])
        variant.pop('launch_modes', None)
        lines.extend([row['id']+')', steam._script(variant, dependency_plan, tuple(row['arguments'])), ';;'])
    lines.extend(['*) echo "GameDeck : mode inconnu, aucun jeu lancé." >&2; exit 1 ;;', 'esac', ''])
    return '\n'.join(lines)
