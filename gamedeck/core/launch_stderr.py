"""The launcher rule that keeps the error output of a Windows game's last start, for core/launch_causes.

A game started from its Steam shortcut wrote its errors to Steam's output, where nobody reads them: Wine's « Call from …
to unimplemented function shell32.dll.SHGetFolderPathW, aborting » was only seen by starting the game
by hand. For the Windows runners (Proton, UMU, Wine), the wrapper now sends its error output, and the game's, to
``Runtime/stderr-<game>.log``: emptied at each start, written by the kernel straight to the file (no pipe and no extra
process that could break the game's output), owner-only. Proton and UMU start their Wine with ``WINEDEBUG=-all``, so
only real errors land there; for plain Wine, ``fixme`` lines are turned off unless the player set ``WINEDEBUG`` himself.
Native games keep their output as before.
"""
MARK = '_gd_stderr2'  # a wrapper without it was written before the rule: startup restages it once (+tool line)


def stderr_shell():
    return f'''# GameDeck: the error output of this start, read when the game closes at once (Proton, UMU, Wine)
{MARK}() {{
  case "${{GD_RT_RUNNER:-}}" in proton|umu|wine) ;; *) return 0 ;; esac
  [ -n "${{GD_RT_DIR:-}}" ] && [ -n "${{GD_RT_KEY:-}}" ] || return 0
  local gd_err="$GD_RT_DIR/stderr-$GD_RT_KEY.log"
  [ ! -L "$gd_err" ] || return 0
  ( umask 077; : > "$gd_err" ) 2>/dev/null || return 0
  chmod 600 "$gd_err" 2>/dev/null || true
  # The Proton this wrapper really starts, for the card (the default one may be another)
  local gd_tool; gd_tool="$(grep -o -m1 'compatibilitytools[.]d/[^/[:space:]]*/proton' "$0" 2>/dev/null | cut -d/ -f2)"
  [ -z "$gd_tool" ] || printf 'gamedeck-tool: %s\\n' "$gd_tool" >>"$gd_err"
  [ "$GD_RT_RUNNER" != "wine" ] || export WINEDEBUG="${{WINEDEBUG:-fixme-all}}"
  exec 2>>"$gd_err"
}}
{MARK}
unset -f {MARK}
'''


__all__ = ['MARK', 'stderr_shell']
