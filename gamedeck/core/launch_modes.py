"""Local multi-mode plan. Not a command channel and not an online readiness claim."""
import hashlib
import json
import re
from pathlib import Path
from .launch_mode_same import same_plan
from .launch_mode_targets import ModeTargetError, inspect_target, relative_target


class LaunchModeError(ValueError):
    pass


def _digest(value):
    try:
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8','backslashreplace')).hexdigest()
    except (TypeError, ValueError, RecursionError) as exc:
        raise LaunchModeError('invalid_modes') from exc


def game_binding(game):
    fields = ('id', 'catalog_id', 'catalog_provider', 'catalog_source_id', 'install_dir', 'runner', 'prefix', 'compat_tool')
    if not isinstance(game, dict) or not game.get('id') or not game.get('install_dir'):
        raise LaunchModeError('installation_unavailable')
    values = {key: game.get(key) for key in fields}
    if any(value is not None and (not isinstance(value, str) or len(value) > 4096 or any(ord(c) < 32 for c in value)) for value in values.values()):
        raise LaunchModeError('invalid_installation')
    if game.get('adopted_external') or game.get('adopted_shortcut') or game.get('steam_native_link'):
        raise LaunchModeError('external_installation')
    source = game.get('source_identity')
    if source is not None:
        if not isinstance(source, dict):
            raise LaunchModeError('invalid_source_identity')
        identity = {key: source.get(key) for key in ('state', 'configured_origin', 'published_source_id')}
        if any(value is not None and (not isinstance(value, str) or len(value) > 256) for value in identity.values()):
            raise LaunchModeError('invalid_source_identity')
        values['source_identity'] = identity
    return _digest(values)


def _descriptors(targets, recipe):
    if not isinstance(targets, list) or not 1 <= len(targets) <= 8 or not isinstance(recipe, str) or not re.fullmatch(r'[a-z0-9][a-z0-9._-]{0,63}', recipe):
        raise LaunchModeError('invalid_modes')
    rows, identifiers = [], set()
    for target in targets:
        if not isinstance(target, dict):
            raise LaunchModeError('invalid_mode')
        mode, label = target.get('id'), target.get('label')
        if not isinstance(mode, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,31}', mode) or mode in identifiers:
            raise LaunchModeError('invalid_mode_id')
        if not isinstance(label, str) or not label.strip() or len(label) > 64 or any(ord(c) < 32 for c in label):
            raise LaunchModeError('invalid_mode_label')
        args = target.get('arguments', [])
        if not isinstance(args, list) or len(args) > 16 or any(not isinstance(a, str) or len(a) > 256 or any(ord(c) < 32 for c in a) for a in args):
            raise LaunchModeError('invalid_mode_arguments')
        try:
            relative = str(relative_target(target.get('executable')))
        except ModeTargetError as exc:
            raise LaunchModeError('mode_target_unavailable') from exc
        identifiers.add(mode)
        rows.append({'id': mode, 'label': label.strip(), 'executable': relative, 'arguments': list(args)})
    return rows


def prepare_modes(game, targets, recipe):
    """Only a reviewed recipe or explicit local configuration may call this."""
    binding = game_binding(game)
    descriptors = _descriptors(targets, recipe)
    rows, files, roots = [], set(), set()
    for target in descriptors:
        mode, label, args = target['id'], target['label'], target['arguments']
        try:
            relative = str(relative_target(target.get('executable')))
            snapshot = inspect_target(game['install_dir'], relative, game['runner'])
        except (ModeTargetError, KeyError) as exc:
            raise LaunchModeError('mode_target_unavailable') from exc
        identity = (tuple(snapshot['file'][:2]), tuple(args))
        if identity in files:
            raise LaunchModeError('duplicate_mode_target')
        roots.add(tuple(snapshot['root']))
        if len(roots) > 1:
            raise LaunchModeError('installation_changed')
        files.add(identity)
        rows.append({'id': mode, 'label': label.strip(), 'executable': relative, 'arguments': list(args), 'snapshot': snapshot})
    body = {'schema': 1, 'game_binding': binding, 'recipe': recipe, 'modes': rows}
    return {**body, 'revision': _digest(body)}


def validate_plan(game, plan):
    if not isinstance(plan, dict) or type(plan.get('schema')) is not int or plan['schema'] != 1 or plan.get('game_binding') != game_binding(game):
        raise LaunchModeError('installation_changed')
    if set(plan) != {'schema', 'game_binding', 'recipe', 'modes', 'revision'}:
        raise LaunchModeError('invalid_modes')
    rows = plan.get('modes')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 8:
        raise LaunchModeError('invalid_modes')
    for row in rows:
        if not isinstance(row, dict) or set(row) != {'id', 'label', 'executable', 'arguments', 'snapshot'}:
            raise LaunchModeError('invalid_modes')
        snap = row['snapshot']
        if not isinstance(snap, dict) or set(snap) != {'root', 'file', 'header_sha256'}:
            raise LaunchModeError('invalid_modes')
        for key, size in [('root', 2), ('file', 5)]:
            values = snap[key]
            if not isinstance(values, list) or len(values) != size or any(type(v) is not int or not 0 <= v < 2**64 for v in values):
                raise LaunchModeError('invalid_modes')
        if not isinstance(snap['header_sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', snap['header_sha256']):
            raise LaunchModeError('invalid_modes')
    _descriptors(rows, plan.get('recipe'))  # Bound types/lengths before serializing old snapshots.
    body = {k: plan.get(k) for k in ('schema', 'game_binding', 'recipe', 'modes')}
    if not isinstance(plan.get('revision'), str) or plan['revision'] != _digest(body):
        raise LaunchModeError('modes_changed')
    return rows


def mode_options(game, plan):
    rows = validate_plan(game, plan)
    fresh = prepare_modes(game, [{k: row[k] for k in ('id', 'label', 'executable', 'arguments')} for row in rows], plan.get('recipe'))
    if not same_plan(plan, fresh):  # the device number of a snapshot is not the file: see launch_mode_same
        raise LaunchModeError('mode_target_changed')
    return {'revision': plan['revision'], 'game_id': game['id'], 'modes': [{'id': row['id'], 'label': row['label']} for row in rows]}


def resolve_mode(game, plan, mode, revision):
    options = mode_options(game, plan)
    if revision != options['revision']:
        raise LaunchModeError('stale_choice')
    row = next((r for r in plan['modes'] if r['id'] == mode), None)
    if row is None:
        raise LaunchModeError('unknown_mode')
    return {**game, 'executable': str(Path(game['install_dir']) / row['executable']), 'launch_mode_id': mode, 'launch_mode_arguments': list(row['arguments'])}
