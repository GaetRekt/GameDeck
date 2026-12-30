"""The launcher rule that starts ``fix_credits_close`` beside the game."""
import shlex
from pathlib import Path

from . import fix_credits_close

MARK = '_gd_fix_credits'  # a wrapper without it was written before the rule: startup restages it once
FIX_CREDITS = MARK


def fix_credits_shell():
    helper=shlex.quote(str(Path(fix_credits_close.__file__).resolve()))
    return f'''# GameDeck: a fix's small « Credits » box hidden behind the game is closed like its OK button (4 min at most)
{FIX_CREDITS}() {{
  [ -n "${{DISPLAY:-}}" ] && [ -r {helper} ] || return 0
  local gd_py; gd_py=$(command -v python3 2>/dev/null) || return 0
  ( setsid "$gd_py" -I {helper} --parent $$ --seconds 240 --log "${{GD_RT_DIR:-/nonexistent}}/fix-credits.log" </dev/null >/dev/null 2>&1 & ) 2>/dev/null || true
}}
{FIX_CREDITS}
unset -f {FIX_CREDITS}
'''
