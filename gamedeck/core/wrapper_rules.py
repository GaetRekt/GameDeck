"""The rules every wrapper GameDeck writes carries. A wrapper that misses one was written before it: restaged once."""
from . import stray_gamepad
from .game_web_pages import MARK as WEB_PAGES, ASKED as WEB_ASKED, SIGN_IN, web_pages_env, web_pages_shell
from .fix_credits_rule import MARK as FIX_CREDITS, fix_credits_shell
from .launch_stderr import MARK as STDERR, stderr_shell   # The error output of a Windows game's last start

STRAY_GAMEPAD=stray_gamepad.MARK

MARKS=(STRAY_GAMEPAD,WEB_PAGES,FIX_CREDITS,WEB_ASKED,SIGN_IN,STDERR)


def current(text):
    return all(mark in text for mark in MARKS)


def rules_shell(home):
    return stray_gamepad.stray_gamepad_shell()+web_pages_shell(home)+fix_credits_shell()+stderr_shell()


def rules_env(env,home,log,ensure_dir,ctx=None):
    """The same rules for a game started from GameDeck's own panel."""
    stray_gamepad.ignore_stray_gamepad(env,log)
    web_pages_env(env,home,ensure_dir,ctx)
