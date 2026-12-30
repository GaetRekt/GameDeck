"""Low-overhead game-session crash assistance.

The Steam launcher writes a tiny start/end marker.  This helper combines that exact
exit code (when GameDeck owns the launcher) with Steam's session lifetime event.
"""
from __future__ import annotations
import time
from ..core.redaction import redact_text
from ..core.i18n import tr
from ..core.launch_causes import QUICK, for_game as causes_of


def track_session_duration(app,app_id,running):
    starts=getattr(app,'_crash_session_started',None)
    if starts is None:starts={};app._crash_session_started=starts
    now=time.time()
    if running:starts[app_id]=now;return 0
    started=starts.pop(app_id,None)
    return max(0,int(now-started)) if started else 0


PLAYED=60
CRASH_SIGNALS={132,134,135,136,139}


def habitual_exit(app,game,code,ended_at):
    """This game already ended with this very code after a session long enough to have been played.

    Measured on two consoles: Stardew Valley's own « Exit » returns 255 under Proton, and each
    normal quit was announced as an abnormal stop."""
    history=getattr(app.steam,'launch_diagnostics',None)
    if not callable(history) or not game:return False
    from ..core.session_own_time import components_end,own_duration
    prepared=components_end(getattr(app,'home',None),game.get('id')) if getattr(app,'home',None) else []
    def same(row):
        try:
            ts=int(row.get('ts') or 0);took=int(row.get('duration') or 0)
            return (row.get('event')=='end' and row.get('game_id')==game.get('id') and int(row.get('exit_code') or 0)==int(code)
                    and own_duration(ts-took,ts,took,prepared)>=PLAYED and ts<int(ended_at or 0))   # A session spent installing components was not played
        except (TypeError,ValueError):return False
    return any(same(row) for row in history(500) or [])


def abnormal_exit(app,game,exact):
    """A non-zero code is a failed start when the game stopped before it could be played, or a crash signal — unless
    it is this game's habit. A game that was played and then quit says nothing by its exit code."""
    code=exact.get('exit_code') if exact else None
    if code is None or int(code)==0:return False
    try:   # A stop announced by whoever made it is not a failed start
        from ..core.stop_request import requested
        if requested(app.steam.home,app.steam._runtime_key(game),exact.get('started_at'),exact.get('ended_at')):return False
    except Exception:pass
    if habitual_exit(app,game,code,exact.get('ended_at')):return False
    return int(exact.get('duration') or 0)<PLAYED or int(code) in CRASH_SIGNALS


WINDOWS=('.exe','.msi','.bat','.cmd','.com');NATIVE=('','.sh','.x86_64','.x86','.appimage','.bin','.py')


def program_kind(game):
    """« windows » or « native » for the program a game starts, '' when its name does not tell: the dialog then offers
    only the ways that can run it. Seen on a console: Castle Crashers (`castle.exe`) stopped
    after 7 s and the first choice, under the focus, was « Réessayer en natif »."""
    path=(game or {}).get('executable') if isinstance(game,dict) else None
    name=path.rsplit('/',1)[-1] if isinstance(path,str) else ''
    if not name:return ''
    suffix=('.'+name.rsplit('.',1)[-1].casefold()) if '.' in name else ''
    return 'windows' if suffix in WINDOWS else 'native' if suffix in NATIVE else ''


def proton_hint(app,game,used=''):
    """One sentence when the game stopped for want of another Proton: which to add, or which GameDeck takes next."""
    try:
        if not game or game.get('runner')!='proton':return ''
        from ..core.proton_generation import advice
        return advice(game,app.compat.discover(),used)
    except Exception:return ''


def proton_install(app,game,used=''):
    """The Steam tool the window offers to install (its AppID) when the hint says a Proton 10 is missing, else 0."""
    try:
        if not game or game.get('runner')!='proton':return 0
        from ..core.proton_generation import to_install
        return to_install(game,app.compat.discover(),used)
    except Exception:return 0


def proton_said(app,game,used=''):
    """`hint` and `proton_install` of the window; a missing Proton 10 is fetched by GameDeck itself (proton_needed)."""
    try:
        from .proton_needed import said
        return said(app,game,used)
    except Exception:return {'hint':proton_hint(app,game,used),'proton_install':proton_install(app,game,used)}


def launchers_of(app,game):
    """The launcher shortcuts this game is played through, offered first by the window (see community_plays)."""
    try:
        from ..core.community_plays import for_stop
        return for_stop(app,game) if game and not (game.get('adopted_shortcut') or game.get('adopted_external')) else []
    except Exception:return []


def learn_start(app,game,exact,failed):
    """Notes what this start taught about the Proton generation that starts the game (see `proton_generation`), and
    rewrites its launcher when the next start is to take another one. Returns (the game as it is now, the tool used)."""
    try:
        if not game or not exact or game.get('runner')!='proton' or getattr(app,'compat',None) is None:return game,''
        from ..core.launcher_loader import launcher_behind,client_rules,STAGED
        if launcher_behind(game):  # An installation from before the rule for a game's own Steam client library
            app.restage(game);app.library.merge(game.get('id'),{STAGED:client_rules(game)});app.logs.add('info',f"lanceur réécrit · bibliothèque Steam propre au jeu · {str(game.get('id') or '')[:80]}")
        from ..core.proton_generation import learn,MEMORY
        tools=app.compat.discover();used=app.compat.for_game(game)
        chosen=str(game.get('compat_tool') or '');default=tools[0]['path'] if tools else ''
        if chosen and chosen!=default:return game,used      # the player's own choice teaches nothing about GameDeck's
        ended=int(exact.get('ended_at') or 0);known=game.get(MEMORY) if isinstance(game.get(MEMORY),dict) else {}
        if ended<=int(known.get('at') or 0):return game,''      # this very start was already counted
        learnt=learn(game,tools,used,bool(failed),exact.get('duration'))
        if learnt is None:return game,used
        learnt['at']=ended
        merged=app.library.merge(game.get('id'),{MEMORY:learnt});fresh=merged.get('game') if isinstance(merged,dict) and merged.get('ok') else None
        if not fresh:return game,used
        if app.compat.for_game(fresh)!=used:app.restage(fresh)
        app.logs.add('info',f"proton: {str(game.get('id') or '')[:80]} · outils en échec {learnt.get('failed')} · joué avec {learnt.get('played') or '-'} · un arrêt avec {learnt.get('once') or '-'}")
        return fresh,used
    except Exception as e:
        app.logs.add('warning',f'proton memory: {redact_text(e)}');return game,''


def apply_crash_assist(app,app_id,running,result,generic_seconds):
    if running or (isinstance(result,dict) and result.get('state')=='cancelled'):return result
    try:
        cfg=app.settings.get();entry=app.catalog.by_appid(app_id)
        seconds=int((result or {}).get('seconds') or generic_seconds or 0) if isinstance(result,dict) else generic_seconds
        assist=None
        if entry and cfg.get('crash_assist_managed',True):
            game=app.library.get(entry.get('installed_game_id')) if entry.get('installed_game_id') else None
            exact=app.steam.launch_result(game,240) if game and not entry.get('adopted_external') else {}
            exit_code=exact.get('exit_code') if exact else None
            failed=abnormal_exit(app,game,exact);prepared=bool(exact and exact.get('prepared'))   # Components ran in this session
            if prepared:seconds=int(exact.get('duration') or 0)     # the game's own seconds: what is judged, and what the window says
            quick=bool(game) and 0<seconds<QUICK   # Closed at once — the causes its logs tell (core/launch_causes)
            causes=causes_of(app,game,exact) if quick else []
            suspected=failed or (seconds>0 and seconds<=8) or (prepared and seconds<=8) or bool(causes)
            from .own_start import note as note_own_start;note_own_start(app,game,exact,failed)   # A game that only starts by its launcher
            game,used=learn_start(app,game,exact,failed)
            if suspected:
                diag=app.steam.crash_diagnostics(game) if game and hasattr(app.steam,'crash_diagnostics') else {}
                assist={'offer':True,'managed':bool(game and not entry.get('adopted_external')),'external':bool(entry.get('adopted_external')),
                        'catalog_id':entry.get('id'),'game_id':(game or {}).get('id') or '','title':entry.get('title') or (game or {}).get('title') or 'Jeu',
                        'seconds':seconds,'exit_code':exit_code,'runner':(game or {}).get('runner') or '','program':program_kind(game),
                        'reason':'exit-code' if failed else 'short-session','diagnostic':diag,**proton_said(app,game,used),'launchers':launchers_of(app,game),
                        'quick':quick,'causes':causes}
                if game and not assist.get('hint'):   # A native program the system lacks libraries for
                    from ..core.native_libs import hint as native_hint;assist['hint']=native_hint(game)
                if game and not assist.get('hint'):   # A Microsoft Store build; a repair archive kept with the game
                    from ..core.store_edition import hint as store_hint;from ..core.repair_extras import hint as repair_hint;from ..core.server_package import hint as server_hint
                    assist['hint']=server_hint(game) or store_hint(game) or repair_hint(game)
        elif not entry and cfg.get('crash_assist_external',False) and generic_seconds>0 and generic_seconds<=8:
            assist={'offer':True,'managed':False,'external':True,'catalog_id':'','game_id':'','title':tr('Jeu Steam', 'Steam game'),'seconds':generic_seconds,'exit_code':None,'runner':'','reason':'short-session'}
        if not assist:
            if entry:return result
            from .launcher_short_end import with_short_end;return with_short_end(app,app_id,result)   # a launcher's shortcut: not a game of the catalogue
        diag=assist.get('diagnostic') or {};compat=str(diag.get('compat_tool') or '').rsplit('/',1)[-1] or '-'
        app.logs.add('warning',f"crash-assist: app={app_id} catalog={assist.get('catalog_id') or '-'} seconds={assist.get('seconds')} exit={assist.get('exit_code') if assist.get('exit_code') is not None else '?'} runner={assist.get('runner') or '-'} compat={compat} exe={diag.get('executable_exists','?')} launcher={diag.get('launcher_exists','?')} reason={assist.get('reason')}")
        return {**result,'crash_assist':assist} if isinstance(result,dict) else {'ok':True,'state':'stopped','seconds':generic_seconds,'crash_assist':assist}
    except Exception as e:
        app.logs.add('warning',f'crash-assist diagnostic: {redact_text(e)}');return result
