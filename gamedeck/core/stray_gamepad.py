"""A board that only declares a joystick is not the player's controller.

A Raspberry Pi Pico left plugged into the console enumerates as a joystick; games then read it
as player one and the real controller arrives second, or not at all. GameDeck hides it from the
process of the game it starts, never from Steam or from the system, and only while Steam's
virtual pad is there too: somebody who plays with such a board alone keeps it. An allow-list
set by the player (``SDL_GAMECONTROLLER_IGNORE_DEVICES_EXCEPT``) always wins.
"""
from pathlib import Path
import shlex

SYS_INPUT=Path('/sys/class/input')
STRAY=('2e8a','00c0')
STEAM_PAD=('28de','11ff')
HINT='SDL_GAMECONTROLLER_IGNORE_DEVICES'
ENTRY=f'0x{STRAY[0]}/0x{STRAY[1]}'
MARK='_gd_stray_pad'  # a wrapper without it was written before the rule: startup restages it once

def _devices(sys_root):
    result=set()
    try:paths=list(Path(sys_root).glob('event*/device/id'))[:128]
    except OSError:return result
    for path in paths:
        try:result.add(((path/'vendor').read_text()[:16].strip().lower(),(path/'product').read_text()[:16].strip().lower()))
        except OSError:pass
    return result

def ignore_stray_gamepad(env,log=None,*,sys_root=None):
    """Append the board to the game's own ignore list; True when it is hidden for this launch."""
    if env.get(HINT+'_EXCEPT'):return False
    if not {STRAY,STEAM_PAD}<=_devices(SYS_INPUT if sys_root is None else sys_root):return False
    current=env.get(HINT,'')
    if ENTRY not in [s.strip().lower() for s in current.split(',')]:
        env[HINT]=(current+',' if current else '')+ENTRY
        if log:log('info','Carte Raspberry Pi Pico ignorée comme manette pour ce jeu seulement')
    return True

def stray_gamepad_shell(*,sys_root=None):
    root=shlex.quote(str(SYS_INPUT if sys_root is None else sys_root))
    return f'''# GameDeck: a board that only declares a joystick is hidden from this game's process
{MARK}() {{
  local gd_stray=0 gd_steam=0 gd_id gd_vendor gd_product
  [ -z "${{{HINT}_EXCEPT:-}}" ] || return 0
  for gd_id in {root}/event*/device/id; do
    [ -r "$gd_id/vendor" ] && [ -r "$gd_id/product" ] || continue
    IFS= read -r gd_vendor < "$gd_id/vendor" || continue
    IFS= read -r gd_product < "$gd_id/product" || continue
    case "${{gd_vendor,,}}:${{gd_product,,}}" in
      {STRAY[0]}:{STRAY[1]}) gd_stray=1 ;; {STEAM_PAD[0]}:{STEAM_PAD[1]}) gd_steam=1 ;;
    esac
  done
  [ "$gd_stray:$gd_steam" = 1:1 ] || return 0
  case ",${{{HINT},,}}," in
    *,{ENTRY},*) ;; *) export {HINT}="${{{HINT}:+${HINT},}}{ENTRY}" ;;
  esac
}}
{MARK}
unset -f {MARK}
'''
