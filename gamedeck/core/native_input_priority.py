"""Prioritize Steam Input for old SDL enumerators; keep all pads and user policy."""
from itertools import islice
import os
from pathlib import Path
import re
import shlex
import stat

SYS_INPUT = Path('/sys/class/input')
DEV_INPUT = Path('/dev/input')

def _read(path):
    with path.open() as stream:
        return stream.read(128).strip()

def _devices(sys_root, dev_root):
    try:
        paths = list(islice(Path(sys_root).glob('event*'), 128))
    except OSError:
        return []
    found = []
    for event in paths:
        node = re.fullmatch(r'event([0-9]{1,5})', event.name)
        if not node:
            continue
        try:
            device = event/'device'
            if (_read(device/'id/vendor').lower(), _read(device/'id/product').lower()) != ('28de', '11ff'):
                continue
            slot = re.search(r' (0|[1-9]|1[0-5])$', _read(device/'name'))
            path = Path(dev_root)/event.name
            if slot and stat.S_ISCHR(path.stat().st_mode) and os.access(path, os.R_OK):
                found.append((int(slot[1]), int(node[1]), str(path)))
        except OSError:
            continue
    return [path for _, _, path in sorted(found)[:16]]

def apply_native_input_priority(game, env, *, sys_root=None, dev_root=None):
    if game.get('runner', 'native') != 'native' or 'SDL_JOYSTICK_DEVICE' in env:
        return False
    paths = _devices(SYS_INPUT if sys_root is None else sys_root, DEV_INPUT if dev_root is None else dev_root)
    if not paths:
        return False
    env['SDL_JOYSTICK_DEVICE'] = ':'.join(paths)
    return True

def native_input_priority_shell(game, *, sys_root=None, dev_root=None):
    if game.get('runner', 'native') != 'native':
        return ''
    root = shlex.quote(str(SYS_INPUT if sys_root is None else sys_root))
    dev = shlex.quote(str(DEV_INPUT if dev_root is None else dev_root))
    return f'''# GameDeck: process-only Steam Input priority, no device filtering
_gd_native_input_priority() {{
  [[ ! -v SDL_JOYSTICK_DEVICE ]] || return 0
  local gd_event gd_vendor gd_product gd_name gd_node gd_slot gd_key gd_i gd_count=0 gd_seen=0 gd_hint=''
  local -a gd_keys=() gd_nodes=()
  for gd_event in {root}/event*; do
    (( ++gd_seen )); (( gd_seen <= 128 )) || break
    gd_node="${{gd_event##*/}}"
    [[ "$gd_node" =~ ^event([0-9]{{1,5}})$ ]] || continue
    gd_key=$((10#${{BASH_REMATCH[1]}}))
    IFS= read -r gd_vendor < "$gd_event/device/id/vendor" 2>/dev/null || continue
    IFS= read -r gd_product < "$gd_event/device/id/product" 2>/dev/null || continue
    [[ "${{gd_vendor,,}}:${{gd_product,,}}" == 28de:11ff ]] || continue
    IFS= read -r gd_name < "$gd_event/device/name" 2>/dev/null || continue
    [[ "$gd_name" =~ [[:space:]](0|[1-9]|1[0-5])$ ]] || continue
    gd_slot="${{BASH_REMATCH[1]}}"
    [[ -c {dev}/"$gd_node" && -r {dev}/"$gd_node" ]] || continue
    gd_key=$((gd_slot * 100000 + gd_key)); gd_i=$gd_count
    while (( gd_i > 0 )) && (( gd_keys[gd_i-1] > gd_key )); do
      gd_keys[gd_i]="${{gd_keys[gd_i-1]}}"; gd_nodes[gd_i]="${{gd_nodes[gd_i-1]}}"; (( gd_i-- ))
    done
    gd_keys[gd_i]="$gd_key"; gd_nodes[gd_i]={dev}/"$gd_node"
    if (( gd_count < 16 )); then (( ++gd_count )); fi
  done
  for ((gd_i=0;gd_i<gd_count;gd_i++)); do
    gd_hint="${{gd_hint:+$gd_hint:}}${{gd_nodes[gd_i]}}"
  done
  [[ -z "$gd_hint" ]] || export SDL_JOYSTICK_DEVICE="$gd_hint"
  return 0
}}
_gd_native_input_priority
unset -f _gd_native_input_priority
'''


def prepare_native_input(game, env, log):
    apply_native_input_priority(game,env)
