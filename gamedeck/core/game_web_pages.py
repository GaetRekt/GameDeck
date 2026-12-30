"""A web page a game asks for never reaches the desktop's own fallbacks.

The fix of a game opened its site at launch; Wine called ``xdg-open``, the system had no
browser, and its last resort was a terminal — an interactive shell, full screen, over the game, that a controller
cannot close. For the process of the game it starts, and in game mode only, GameDeck puts its own ``xdg-open`` first
on the PATH: a fix's own site is not opened, any other http(s) page goes to Steam's browser, and everything else
(a file, another scheme, a desktop session) goes to the system's ``xdg-open`` as before.
"""
import shlex
from pathlib import Path

MARK='_gd_web_pages'  # a wrapper without it was written before the rule: startup restages it once
QUIET=('online-fix.me',)  # a fix's own site, opened at its first launches: not shown at all
FOLDER='Games/GameDeck/Runtime/web'
SIGN_IN='GD_SIGN_IN'  # A wrapper without it was written before the Epic QR card: restaged once
ASKED='GD_WEB_ASKED'  # A wrapper without it was written before the hosts were noted: restaged once

SHIM='''#!/bin/sh
# GameDeck: written by the launcher of a game, for that game's process only.
gd_self=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || exit 3
gd_rest=; gd_ifs=$IFS; IFS=:
for gd_dir in $PATH; do [ "$gd_dir" = "$gd_self" ] || gd_rest="${gd_rest:+$gd_rest:}$gd_dir"; done
IFS=$gd_ifs
gd_host=
case "$1" in
  [Hh][Tt][Tt][Pp]://*|[Hh][Tt][Tt][Pp][Ss]://*)
    gd_host="${1#*://}"; gd_host="${gd_host%%[/?#]*}"; gd_host="${gd_host##*@}"; gd_host="${gd_host%%:*}"
    gd_host=$(printf %s "$gd_host" | tr 'A-Z' 'a-z' | tr -cd 'a-z0-9.-' | cut -c1-120)
    [ -z "${GD_WEB_ASKED:-}" ] || [ -z "$gd_host" ] || [ -L "$GD_WEB_ASKED" ] || [ "$(wc -c < "$GD_WEB_ASKED" 2>/dev/null || echo 0)" -ge 65536 ] || ( umask 077; printf '%s\t%s\n' "$(date +%s)" "$gd_host" >> "$GD_WEB_ASKED" ) 2>/dev/null || true
    # The host only (never the address) for the descriptor; an Epic device sign-in goes to the QR card, in memory
    case ".$gd_host:$1" in *.epicgames.com:*'?user_code='*|*.epicgames.com:*'&user_code='*|*.epicgames.com:*'?userCode='*|*.epicgames.com:*'&userCode='*)
      [ -z "${GD_SIGN_IN:-}" ] || [ -L "$GD_SIGN_IN" ] || [ "${#1}" -gt 4000 ] || ( umask 077; printf '%s\n' "$1" > "$GD_SIGN_IN.tmp" && mv -f "$GD_SIGN_IN.tmp" "$GD_SIGN_IN" ) 2>/dev/null || true ;;
    esac ;;
esac
gd_game_mode=0
case "$(printf %s "${XDG_CURRENT_DESKTOP:-}" | tr 'A-Z' 'a-z')" in *gamescope*) gd_game_mode=1 ;; esac
[ -z "${GAMESCOPE_WAYLAND_DISPLAY:-}" ] || gd_game_mode=1
if [ "$gd_game_mode" = 1 ]; then
  case "$1" in
    [Hh][Tt][Tt][Pp]://*|[Hh][Tt][Tt][Pp][Ss]://*)
      case ".$gd_host" in @QUIET@) exit 0 ;; esac
      gd_steam=$(PATH="$gd_rest" command -v steam 2>/dev/null) || exit 0
      PATH="$gd_rest" exec "$gd_steam" -ifrunning "steam://openurl/$1" ;;
  esac
fi
gd_next=$(PATH="$gd_rest" command -v xdg-open 2>/dev/null) || exit 3
PATH="$gd_rest" exec "$gd_next" "$@"
'''.replace('@QUIET@','|'.join('*.'+host for host in QUIET))


def web_pages_shell(home):
    folder=shlex.quote(str(Path(home)/FOLDER))
    return f'''# GameDeck: a web page asked for by this game never reaches a desktop fallback (a terminal over the game)
{MARK}() {{
  local gd_dir={folder} gd_tmp
  ( umask 077; mkdir -p "$gd_dir" ) 2>/dev/null || return 0
  [ -d "$gd_dir" ] && [ ! -L "$gd_dir" ] && [ -O "$gd_dir" ] || return 0
  gd_tmp="$gd_dir/.xdg-open.$$"
  cat > "$gd_tmp" 2>/dev/null <<'GD_WEB_PAGES' || return 0
{SHIM}GD_WEB_PAGES
  chmod 700 "$gd_tmp" 2>/dev/null && mv -f "$gd_tmp" "$gd_dir/xdg-open" 2>/dev/null || {{ rm -f "$gd_tmp" 2>/dev/null; return 0; }}
  export PATH="$gd_dir:$PATH"
  [ -z "${{GD_RT_KEY:-}}" ] || [ -z "${{GD_RT_DIR:-}}" ] || export GD_WEB_ASKED="$GD_RT_DIR/web-asked-$GD_RT_KEY.log"   # {ASKED}
  [ -z "${{GD_RT_KEY:-}}" ] || [ ! -d "${{XDG_RUNTIME_DIR:-/nonexistent}}" ] || [ ! -O "$XDG_RUNTIME_DIR" ] || export GD_SIGN_IN="$XDG_RUNTIME_DIR/gamedeck-sign-in-$GD_RT_KEY.url"   # {SIGN_IN}
}}
{MARK}
unset -f {MARK}
'''


def web_pages_env(env,home,ensure_dir,ctx=None):
    """The same rule for a game started from GameDeck's own panel; True when it is in force for this launch."""
    folder=Path(home)/FOLDER
    try:
        ensure_dir(folder)
        from .user_io import safe_atomic_write
        safe_atomic_write(folder/'xdg-open',SHIM.encode(),0o700,ctx=ctx)
    except Exception:return False  # a launch never fails for this rule
    env['PATH']=str(folder)+':'+(env.get('PATH') or '/usr/local/bin:/usr/bin:/bin')
    return True
