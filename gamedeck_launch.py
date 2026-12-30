#!/usr/bin/env python3
"""Small user-mode helper used by Steam shortcuts before launching Windows games.

It only installs bundled prerequisites when GameDeck's setting enables that behavior.
The regular launcher script still starts the game afterwards; failures are logged and do
not turn the Steam shortcut into a dead button.
"""
import argparse
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from gamedeck.core.redaction import redact_text


def _load_plan(path):
    """A user-readable plan written by the backend beside the launcher. It
    carries only non-secret fields, so the user-mode helper no longer reads the root state."""
    import json
    try:
        d=json.loads(Path(path).read_text(encoding='utf-8'))
        return d if isinstance(d,dict) else None
    except (OSError,ValueError):
        return None


def main():
    ap=argparse.ArgumentParser(add_help=False)
    ap.add_argument('--home',required=True)
    ap.add_argument('--plan');ap.add_argument('--settings-dir');ap.add_argument('--game-id')
    ns=ap.parse_args()
    from gamedeck.core.launch import Launcher
    from gamedeck.core import windows_deps
    home=Path(ns.home)
    if ns.plan:
        plan=_load_plan(ns.plan)
        if not plan:return 0
        auto=plan.get('windows_deps_auto') is not False
        game=plan.get('game') or {}
    else:
        # Legacy (scripts staged before): read the root state directly. In root mode
        # the files are 0600 and unreadable here, so this path stays a safe no-op until the
        # launcher is restaged (reinstall/update) with a plan.
        if not ns.settings_dir or not ns.game_id:return 0
        from gamedeck.core.library import Library
        from gamedeck.core.settings import Settings
        settings_dir=Path(ns.settings_dir);lib=Library(settings_dir/'library.json');cfg=Settings(settings_dir/'settings.json').get()
        auto=cfg.get('windows_deps_auto') is not False
        game=lib.get(ns.game_id)
    if not game or game.get('runner') not in windows_deps.WINDOWS_RUNNERS:return 0
    try:      # The « safe mode ? » box of a game closed from Steam is not asked (core.unclean_marks)
        from gamedeck.core.unclean_marks import clear;clear(game)
    except Exception:pass
    try:      # The name chosen in GameDeck; a game that would ask « Create Player Profile » finds one (core.player_profiles)
        from gamedeck.core import player_profiles;from gamedeck.core.user_context import active
        kept=player_profiles.read_state(home)
        if kept.get('name'):player_profiles.ensure(game,kept['name'],kept['explicit'],active(),home)
    except Exception:pass
    if not auto:return 0
    items=windows_deps.detect(game.get('install_dir'),executable=game.get('executable'))
    if not items:return 0
    sig=windows_deps.signature(items)
    if game.get('windows_deps_signature')==sig:return 0
    if windows_deps.read_marker(home,game['id']).get('signature')==sig:return 0
    launcher=Launcher(home)
    failed=[]
    # The screen is black meanwhile — the interface is told that a preparation is under way (windows_deps_working).
    from gamedeck.core import windows_deps_working as working
    try:working.begin(home,game,items)
    except Exception:pass
    try:
        for it in items:
            from gamedeck.core.winetricks_run import run_item
            r=run_item(launcher,game,it)
            if not r.get('ok'):failed.append(it['name'])
    finally:working.end(home,game['id'])
    # Same contract as the backend first-launch path: do not retry a broken redist at
    # every game start. The diagnostic/manual action can still reinstall explicitly.
    # Recorded in a user-owned marker, never in library.json (root-owned in root
    # mode, and written by the backend at game start: no lost update, no rerun loop).
    windows_deps.write_marker(home,game['id'],sig,failed)
    return 0

if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as exc:
        # A helper failure must not stop the game. Keep one short line for the Steam
        # launcher's redirected stderr/log while avoiding a traceback with user paths.
        print(f'GameDeck prerequisites: {type(exc).__name__}: {redact_text(exc)}',file=sys.stderr)
        raise SystemExit(0)
