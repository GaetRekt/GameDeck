from .onlinefix_steam_identity import gameid_export
import json
import os
import re
import shlex
from pathlib import Path

from . import windows_deps
from .safety import safe_id
from .runners import find_executable
from .user_io import safe_read_text
from .waiting_launchers import waiting_text

_CTRL = re.compile(r'[\x00-\x1f\x7f]+')
# Adds one DLL rule to WINEDLLOVERRIDES unless the user already set that DLL (shared by Online-Fix and community clients).
_MERGE_RULE = (
    'gd_of_add() {',
    '  local rule="$1" key="${1%%=*}" hay=";${WINEDLLOVERRIDES:-};"',
    '  key="${key,,}"; key="${key// /}"',
    '  hay="${hay,,}"; hay="${hay//,/;}"; hay="${hay// /}"',
    '  case "$hay" in *";$key="*) return 0 ;; esac',
    '  WINEDLLOVERRIDES="${WINEDLLOVERRIDES:+$WINEDLLOVERRIDES;}$rule"',
    '}',
)


# Only an ORPHAN separator a source left where it cut the title — a comma, a colon, a bar, a slash,
# a middle dot, or a dash standing alone after a space (« Outward – », « Deluxe Edition, ») — never a « + » (« N++ »,
# « Disgaea 4 Complete+ », « Pac-Man Museum+ ») nor a dash glued to a word (« -Unity Unions- », « -A- »): 37 titles of the
# console's Catalogue lost a part of their name to a broader rule.
_DANGLING = re.compile(r'(?:[\s,;:|·/]|(?<!\S)[-–—]+)+$')


def clean_title(title):
    """Titles come from remote catalogs: strip control chars (desktop-file/key injection). A title a
    source cut after its separator (« Borderlands: The Pre-Sequel – ») loses that separator — Steam showed it as is;     that separator only, never a « + » nor a dash that belongs to the name."""
    return _DANGLING.sub('', _CTRL.sub(' ', str(title or 'Game')).strip()[:200]) or 'Game'


def _write_atomic(path, text, mode):
    from .user_context import safe_write_text
    safe_write_text(Path(path), text, mode, names=True)  # launchers and desktop entries name files


class SteamIntegration:
    def __init__(self, settings_dir, home=None, compat=None, user_context=None):
        self.settings_dir = Path(settings_dir)
        self.settings_dir.mkdir(parents=True, exist_ok=True)
        self.home = Path(home) if home else Path.home()
        self.compat = compat
        self.user = user_context
        self.desktop_dir = self.home / '.local/share/applications'
        self.launcher_dir = self.home / '.local/share/gamedeck/launchers'
        if self.user:
            self.user.ensure_dir(self.desktop_dir); self.user.ensure_dir(self.launcher_dir)
        else:
            self.desktop_dir.mkdir(parents=True, exist_ok=True); self.launcher_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe(title):
        return ''.join(c if c.isalnum() else '-' for c in str(title)).strip('-').lower()[:60] or 'game'

    def _name(self, game):
        pair = game.get('community_pair_id')
        if isinstance(pair, str) and re.fullmatch(r'community-[0-9a-f]{24}', pair): return pair
        # Title + id: two games with the same title must never share a launcher.
        return f"{self._safe(game.get('title', 'game'))}-{safe_id(game.get('id', 'game'))[:24]}"

    def _prefix(self, game, kind):
        return str(self.home / 'Games/GameDeck/Prefixes' / safe_id(game.get('id', 'game')) / kind)

    def _resolved_compat(self, game):
        tool = game.get('compat_tool') or ''
        if self.compat and game.get('runner') in ('proton', 'umu'):   # UMU too — the tool the launcher really gives it
            tool = self.compat.for_game(game) if game.get('runner') == 'proton' else self.compat.for_umu(game)
        return tool or None

    def _windows_deps_auto(self):
        # Read the current global setting at stage time; the user-mode helper
        # can no longer read the root-owned settings.json itself. Defensive: default True.
        try:
            from .settings import Settings
            return Settings(self.settings_dir / 'settings.json').get().get('windows_deps_auto', True) is not False
        except Exception:
            return True

    def _write_plan(self, plan_path, game):
        plan = windows_deps.build_plan(game, self._windows_deps_auto(), compat_tool=self._resolved_compat(game))
        _write_atomic(plan_path, json.dumps(plan), 0o644)
        if self.user:
            self.user.own(plan_path)

    @staticmethod
    def _onlinefix_shell(game):
        """Return a Steam-home shell prelude for a detected GameDeck-managed fix.

        Steam launches execute this generated script directly, so backend-only env
        injection is insufficient.  Append known local DLL rules without replacing a
        user's own WINEDLLOVERRIDES entry. LinuxRuleZ is deliberately excluded by the
        compatibility profile.
        """
        try:
            from .onlinefix_compat import PREPARE_VERSION, prepare_onlinefix
            profile=game.get('onlinefix_profile') if isinstance(game.get('onlinefix_profile'),dict) else None
            if not profile or not profile.get('detected') or int(profile.get('prepare_version') or 0)<PREPARE_VERSION:
                profile=prepare_onlinefix(game)
                if isinstance(game,dict) and (profile.get('detected') or profile.get('fix_missing') or game.get('onlinefix_profile')):game['onlinefix_profile']=profile   # A profile the files no longer give is replaced
        except Exception:
            return ''
        if not profile.get('detected') or not profile.get('managed'):return ''
        rules=[]
        for rule in profile.get('dll_overrides') or []:
            text=str(rule or '').strip()
            if re.fullmatch(r'[A-Za-z0-9_.-]+=[A-Za-z0-9_,]+',text):rules.append(text)
        appid=int(profile.get('steam_appid') or 0)
        if not rules and not appid:return ''
        lines=['# GameDeck Online-Fix compatibility (preserve user overrides)',*_MERGE_RULE]
        lines.extend(f'gd_of_add {shlex.quote(rule)}' for rule in rules)
        if appid:
            lines.extend([f'export SteamAppId={appid}',gameid_export(appid)])
        lines.extend(['export WINEDLLOVERRIDES','unset -f gd_of_add',''])
        return '\n'.join(lines)

    @staticmethod
    def _client_dll_shell(game):
        """A community client that must be the DLL Wine loads from the game's folder (Black Ops 4 through CB:
        XInput9_1_0.dll); merged like Online-Fix's rules, a user's own entry for that DLL kept."""
        from .launcher_loader import client_rules;rules=client_rules(game)  # + a game that ships its own Steam client library
        if not rules:return ''
        return '\n'.join(['# GameDeck community client DLL (preserve user overrides)',*_MERGE_RULE,
                          *(f'gd_of_add {shlex.quote(rule)}' for rule in rules),'export WINEDLLOVERRIDES','unset -f gd_of_add',''])

    def _runtime_key(self, game):
        return safe_id((game or {}).get('id') or 'game')[:96]

    def _runtime_shell(self, game):
        """Tiny exit telemetry: no stdout capture, no polling, one append at start/end."""
        key=self._runtime_key(game);runner=re.sub(r'[^A-Za-z0-9_.-]+','_',str((game or {}).get('runner') or 'native'))[:32]
        runtime=self.home/'Games/GameDeck/Runtime'
        # The private umask is scoped to the telemetry directory. An earlier version left
        # ``umask 077`` active for the whole wrapper, so every file the game, Wine or
        # Proton created (saves, prefix, shader caches) became owner-only.
        return (f'GD_RT_DIR={shlex.quote(str(runtime))}\n( umask 077; mkdir -p "$GD_RT_DIR" ) 2>/dev/null || true\nchmod 700 "$GD_RT_DIR" 2>/dev/null || true\n'
                f'GD_RT_KEY={shlex.quote(key)}\nGD_RT_RUNNER={shlex.quote(runner)}\nGD_RT_START="$(date +%s)"\n'
                'GD_RT_LOG="$GD_RT_DIR/launch-events.log"\n'
                'if [ -f "$GD_RT_LOG" ] && [ "$(wc -c < "$GD_RT_LOG" 2>/dev/null || echo 0)" -gt 524288 ]; then tail -n 1200 "$GD_RT_LOG" > "$GD_RT_LOG.trim" 2>/dev/null && mv -f "$GD_RT_LOG.trim" "$GD_RT_LOG" || true; fi\n'
                'printf "%s\tstart\t%s\t%s\n" "$GD_RT_START" "$GD_RT_KEY" "$GD_RT_RUNNER" >> "$GD_RT_LOG" 2>/dev/null || true\n'
                'gd_finish(){ GD_RT_CODE=$?; GD_RT_END="$(date +%s)"; GD_RT_DUR=$((GD_RT_END-GD_RT_START)); GD_RT_TMP="$GD_RT_DIR/.launch-$GD_RT_KEY.$$"; '
                'printf "started_at=%s\nended_at=%s\nexit_code=%s\nrunner=%s\nduration=%s\n" "$GD_RT_START" "$GD_RT_END" "$GD_RT_CODE" "$GD_RT_RUNNER" "$GD_RT_DUR" > "$GD_RT_TMP" 2>/dev/null || true; '
                'mv -f "$GD_RT_TMP" "$GD_RT_DIR/launch-$GD_RT_KEY.last" 2>/dev/null || true; '
                'printf "%s\tend\t%s\t%s\t%s\t%s\n" "$GD_RT_END" "$GD_RT_KEY" "$GD_RT_RUNNER" "$GD_RT_CODE" "$GD_RT_DUR" >> "$GD_RT_LOG" 2>/dev/null || true; '
                'trap - EXIT; exit "$GD_RT_CODE"; }; trap gd_finish EXIT\n')

    def launch_result(self, game, max_age=180):
        key=self._runtime_key(game);path=self.home/'Games/GameDeck/Runtime'/f'launch-{key}.last'
        try:
            rows={}
            for line in safe_read_text(path,max_bytes=4096).splitlines():
                if '=' in line:
                    k,v=line.split('=',1);rows[k]=v
            ended=int(rows.get('ended_at') or 0);code=int(rows.get('exit_code') or 0);duration=max(0,int(rows.get('duration') or 0))
            import time
            if not ended or time.time()-ended>max(5,int(max_age)):return {}
            from .session_own_time import components_end,own_duration   # The game's own time, without its first-launch components
            started=int(rows.get('started_at') or 0);own=own_duration(started,ended,duration,components_end(self.home,(game or {}).get('id')))
            return {'ended_at':ended,'started_at':started,'exit_code':code,'duration':own,'launcher_duration':duration,'runner':rows.get('runner') or '',**({'prepared':True} if own!=duration else {})}
        except Exception:return {}

    def launch_diagnostics(self, limit=120):
        path=self.home/'Games/GameDeck/Runtime'/'launch-events.log'
        try:
            text=safe_read_text(path,max_bytes=512*1024);rows=[]
            for line in text.splitlines()[-max(1,min(500,int(limit or 120))):]:
                parts=line.split('\t')
                if len(parts)>=4:rows.append({'ts':parts[0],'event':parts[1],'game_id':parts[2],'runner':parts[3],'exit_code':parts[4] if len(parts)>4 else '', 'duration':parts[5] if len(parts)>5 else ''})
            return rows
        except Exception:return []

    def crash_diagnostics(self, game):
        """Cheap post-stop snapshot: stat/config only, never game stdout/stderr."""
        game=game if isinstance(game,dict) else {};exe=Path(str(game.get('executable') or '')).expanduser() if game.get('executable') else None
        compat=str(self._resolved_compat(game) or '')
        launcher=self.launcher_dir/f'{self._name(game)}.sh' if game.get('id') else None
        return {'game_id':str(game.get('id') or ''),'runner':str(game.get('runner') or 'native'),'compat_tool':compat,
                'executable':str(exe or ''),'executable_exists':bool(exe and exe.exists()),'executable_file':bool(exe and exe.is_file()),
                'launcher':str(launcher or ''),'launcher_exists':bool(launcher and launcher.is_file()),'last_result':self.launch_result(game,300)}

    def _script(self, game, plan_path=None, mode_arguments=()):
        if game.get('launch_modes') is not None:
            from .launch_mode_wrapper import render_mode_wrapper
            return render_mode_wrapper(self, game, plan_path)
        from .launch_data import arguments as game_arguments   # launch_data.of's arguments, then an earlier version’s Unreal language
        mode_args = ''.join(shlex.quote(arg)+' ' for arg in (*mode_arguments, *game_arguments(game)))
        exe = str(game.get('executable', ''))
        runner = game.get('runner', 'native')
        workdir = str(Path(exe).parent) if exe else ''
        head = f'cd {shlex.quote(workdir)} 2>/dev/null || true\n' if workdir else ''
        # Steam-home launches bypass the Decky RPC backend. Run the same lightweight
        # prerequisite detector before Windows games so bundled VC++/DirectX installers
        # are not limited to launches initiated from the GameDeck panel. The
        # helper reads a user-readable plan (non-secret) instead of the root-owned state.
        pre = ''
        if runner in {'wine','proton','umu'}:
            python=shlex.quote(str(find_executable('python3',self.home) or 'python3'))
            helper = Path(__file__).resolve().parents[2] / 'gamedeck_launch.py'
            if plan_path is not None:
                pre = (f'{python} {shlex.quote(str(helper))} --home {shlex.quote(str(self.home))} '
                       f'--plan {shlex.quote(str(plan_path))} || true\n')
            else:
                pre = (f'{python} {shlex.quote(str(helper))} --settings-dir {shlex.quote(str(self.settings_dir))} '
                       f'--home {shlex.quote(str(self.home))} --game-id {shlex.quote(str(game.get("id") or ""))} || true\n')
        ofx = self._onlinefix_shell(game) + self._client_dll_shell(game) if runner in {'wine','proton','umu'} else ''
        from .wrapper_rules import rules_shell
        rt=self._runtime_shell(game)+rules_shell(self.home)
        if runner == 'wine':
            prefix = game.get('prefix') or self._prefix(game, 'wine')
            return rt + pre + head + ofx + f'export WINEPREFIX={shlex.quote(prefix)}\nmkdir -p "$WINEPREFIX"\nwine {shlex.quote(exe)} {mode_args}"$@"\n'
        if runner == 'umu':
            prefix=game.get('prefix') or self._prefix(game,'umu')
            gameid=str(game.get('umu_gameid') or f"gamedeck-{safe_id(game.get('id','game'))}")
            extra=f'export STORE={shlex.quote(str(game.get("store")))}\n' if game.get('store') else ''
            umu_tool = self.compat.for_umu(game) if self.compat else game.get('compat_tool') or ''
            if umu_tool:extra += f'export PROTONPATH={shlex.quote(str(umu_tool))}\n'
            umu=find_executable('umu-run', self.home)
            if umu:
                run=f'{shlex.quote(umu)} {shlex.quote(exe)} {mode_args}"$@"\n'
            else:
                run=('UMU_RUN="$(command -v umu-run 2>/dev/null || true)"\n'
                     '[ -n "$UMU_RUN" ] || UMU_RUN="$HOME/.local/bin/umu-run"\n'
                     '[ -x "$UMU_RUN" ] || { echo "GameDeck: umu-run introuvable" >&2; exit 1; }\n'
                     f'"$UMU_RUN" {shlex.quote(exe)} {mode_args}"$@"\n')
            return rt + pre + head + ofx + f'export WINEPREFIX={shlex.quote(prefix)}\nmkdir -p "$WINEPREFIX"\nexport GAMEID={shlex.quote(gameid)}\n' + extra + run
        if runner == 'proton':
            tool = self.compat.for_game(game) if self.compat else game.get('compat_tool') or ''
            if not tool:
                return rt + pre + ('echo "GameDeck: aucun outil Proton trouvé" >&2\n'
                        'command -v zenity >/dev/null && zenity --error --title=GameDeck --text="Aucun outil Proton trouvé." || true\nexit 1\n')
            proton = Path(tool) / 'proton'
            compat = game.get('prefix') or self._prefix(game, 'proton')
            steam = str(self.home / '.steam/root')
            return rt + pre + head + ofx + (f'export STEAM_COMPAT_DATA_PATH={shlex.quote(compat)}\nmkdir -p "$STEAM_COMPAT_DATA_PATH"\n'
                           f'export STEAM_COMPAT_CLIENT_INSTALL_PATH="${{STEAM_COMPAT_CLIENT_INSTALL_PATH:-{steam}}}"\n'
                           f'{shlex.quote(str(proton))} run {shlex.quote(exe)} {mode_args}"$@"\n')
        from .native_input_priority import native_input_priority_shell
        return rt + pre + head + native_input_priority_shell(game) + f'{shlex.quote(exe)} {mode_args}"$@"\n'

    @staticmethod
    def _desktop_exec(path):
        """Quote per the Desktop Entry spec (double quotes, escaped \\ " ` $)."""
        s = str(path)
        if re.fullmatch(r'[A-Za-z0-9/._+-]+', s):
            return s
        return '"' + re.sub(r'([\\"`$])', r'\\\1', s) + '"'

    def stage(self, game):
        from .onlinefix_compat import refresh_saved_profile;refresh_saved_profile(game)   # On the game, not a mode's copy
        name = self._name(game)
        script = self.launcher_dir / f'{name}.sh'
        plan_path = self.launcher_dir / f'{name}.plan.json' if game.get('runner') in windows_deps.WINDOWS_RUNNERS else None
        if plan_path is not None:
            self._write_plan(plan_path, game)
        _write_atomic(script, '#!/usr/bin/env bash\nset -e\n' + self._script(game, plan_path), 0o755)
        if self.user: self.user.own(script)
        desktop = self.desktop_dir / f'gamedeck-{name}.desktop'
        _write_atomic(desktop, '[Desktop Entry]\nType=Application\n' +
                      f"Name={clean_title(game.get('title'))}\nExec={self._desktop_exec(script)}\nTerminal=false\nCategories=Game;\n", 0o644)
        if self.user: self.user.own(desktop)
        return {'ok': True, 'pending': True, 'desktop': str(desktop), 'launcher': str(script), 'start_dir': str(script.parent)}

    def payload(self, game):
        try:
            from .linuxrulez_steam_recipe import detect_linuxrulez_steam_recipe
            recipe=detect_linuxrulez_steam_recipe(game)
        except Exception:
            recipe={'detected':False}
        if recipe.get('detected'):
            return {'ok':True,'id':game.get('id'),'title':clean_title(game.get('title')),
                    'launcher':recipe['executable'],'start_dir':recipe['start_dir'],
                    'steam_appid':game.get('steam_appid'),'icon':(game.get('artwork_cache') or {}).get('icon',''),
                    'direct_shortcut':True,'launch_options':recipe.get('launch_options') or '',
                    'compat_display_name':recipe.get('compat_display_name') or '',
                    'recipe_source':recipe.get('source') or 'linuxrulez-readme'}
        staged = self.stage(game)
        return {'ok': True, 'id': game.get('id'), 'title': clean_title(game.get('title')), 'launcher': staged['launcher'],
                'start_dir': staged['start_dir'], 'steam_appid': game.get('steam_appid'), 'icon': (game.get('artwork_cache') or {}).get('icon', '')}

    def catalog_launcher_path(self, entry):
        return self.launcher_dir / f"{self._safe('catalog-' + str(entry.get('id') or 'catalog'))}.sh"

    def restage_catalog_if_staged(self, entry, installed_game=None):
        """Rewrite an existing catalog launcher (the Steam shortcut target) after the
        install state changed in the backend, without creating launchers for entries that
        were never added to Steam."""
        if installed_game and installed_game.get('steam_native_link'):
            return {'ok':True,'skipped':True,'steam_native':True}
        if not self.catalog_launcher_path(entry).is_file():
            return None
        return self.catalog_stage(entry, installed_game)

    def catalog_stage(self, entry, installed_game=None):
        cid = str(entry.get('id') or 'catalog')
        safe = self._safe('catalog-' + cid)
        script = self.launcher_dir / f'{safe}.sh'
        if installed_game:
            plan_path = self.launcher_dir / f'{safe}.plan.json' if installed_game.get('runner') in windows_deps.WINDOWS_RUNNERS else None
            if plan_path is not None:
                self._write_plan(plan_path, installed_game)
            content = '#!/usr/bin/env bash\nset -e\n' + self._script(installed_game, plan_path)
        else:
            # Fail-safe only: Steam's own action is shown as « Installer »; if a press still reaches this file,
            # it opens nothing, notes the press and ends well (see waiting_launchers).
            content = waiting_text(safe)
        try:
            unchanged = script.is_file() and script.read_text(encoding='utf-8', errors='replace') == content
        except OSError:
            unchanged = False
        if not unchanged:   # Idempotent — the install-state hook may restage the same launcher
            _write_atomic(script, content, 0o755)
            if self.user: self.user.own(script)
        return {'ok': True, 'launcher': str(script), 'start_dir': str(script.parent)}

    def catalog_payload(self, entry, installed_game=None):
        cache = (installed_game or {}).get('artwork_cache') or entry.get('artwork_cache') or {}
        if installed_game:
            try:
                from .linuxrulez_steam_recipe import detect_linuxrulez_steam_recipe
                recipe=detect_linuxrulez_steam_recipe(installed_game)
            except Exception:
                recipe={'detected':False}
            if recipe.get('detected'):
                return {'ok':True,'catalog_id':entry.get('id'),'title':clean_title(entry.get('title')),
                        'launcher':recipe['executable'],'start_dir':recipe['start_dir'],
                        'steam_appid':entry.get('steam_appid'),'icon':cache.get('icon',''),'installed':True,
                        'direct_shortcut':True,'launch_options':recipe.get('launch_options') or '',
                        'compat_display_name':recipe.get('compat_display_name') or '',
                        'recipe_source':recipe.get('source') or 'linuxrulez-readme'}
        staged = self.catalog_stage(entry, installed_game)
        return {'ok': True, 'catalog_id': entry.get('id'), 'title': clean_title(entry.get('title')), 'launcher': staged['launcher'],
                'start_dir': staged['start_dir'], 'steam_appid': entry.get('steam_appid'), 'icon': cache.get('icon', ''), 'installed': bool(installed_game)}

    def unstage(self, game):
        name = self._name(game)
        paths = [self.desktop_dir / f'gamedeck-{name}.desktop', self.launcher_dir / f'{name}.sh',
                 self.launcher_dir / f'{name}.plan.json', self.launcher_dir / f'{name}.modes.json']
        # Launchers of earlier versions were named by title only: remove them only if they belong to this game.
        legacy = self._safe(game.get('title', 'game'))
        old_script = self.launcher_dir / f'{legacy}.sh'
        try:
            exe = str(game.get('executable') or '')
            if exe and old_script.is_file() and shlex.quote(exe) in safe_read_text(old_script, max_bytes=512*1024, errors='ignore'):
                paths += [old_script, self.desktop_dir / f'gamedeck-{legacy}.desktop']
        except OSError:
            pass
        for p in paths:
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
        return {'ok': True}
