"""Display-only GSH documentation: never a mapping, executable or compatibility proof."""
import re

_MODES = ('singleplayer', 'multiplayer')
_SCHEMES = {'keyboard_mouse_emulation', 'native_gamepad'}
_DOCUMENTATION = 'https://docs.cbservers.xyz/guides/controllers'


def _fact(value, key):
    if not isinstance(value, dict):return None
    mode = value.get('mode_id')
    if mode not in _MODES or value.get('base_game_key') != key or value.get('id') != key+':'+mode:return None
    scheme = value.get('input_scheme')
    if not isinstance(scheme, str) or scheme not in _SCHEMES:return None
    if value.get('scope') != 'documented_cb_game_clients_only' or value.get('verification') != 'documented_not_runtime_verified':return None
    provenance = value.get('provenance')
    if not isinstance(provenance, dict) or provenance.get('kind') != 'publisher_documentation' or provenance.get('url') != _DOCUMENTATION:return None
    client = value.get('client_name')
    if client is None:client = ''
    if not isinstance(client, str) or (client and not re.fullmatch(r'[\w .()+-]{1,60}', client)):return None
    return mode, value['input_scheme'], client


def project_input(version, launcher, key, value):
    if type(version) is not int or version != 1 or launcher != 'cb-launcher':return None
    if not isinstance(value, dict) or type(value.get('contract_version')) is not int or value.get('contract_version') != 1:return None
    if value.get('status') not in ('unknown', 'documented'):return None
    raw = value.get('facts')
    if not isinstance(raw, list) or len(raw) > 16:return None
    by_mode = {mode:set() for mode in _MODES}
    if value['status'] == 'documented':
        for item in raw:
            row = _fact(item, key)
            if row is not None:by_mode[row[0]].add(row[1:])
    facts = []
    for mode in _MODES:
        # Conflicting declarations cannot silently choose a client/input scheme.
        if len(by_mode[mode]) != 1:continue
        scheme, client = next(iter(by_mode[mode]))
        facts.append({'mode':mode, 'scheme':scheme, 'client':client})
    return {'status':'documented' if facts else 'unknown', 'facts':facts,
            'runtime_verified':False, 'automatic_configuration':False}
