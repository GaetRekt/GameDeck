"""Stable installer policy facade."""
import time
from .safety import safe_id
from .installer_shared import SKIP_NAMES, SCRIPT_EXT, HELPER_EXE_RE, MAX_SCAN
from .installer_discovery import InstallerDiscoveryMixin
from .installer_roots import InstallerRootsMixin


class InstallerCommonMixin(InstallerDiscoveryMixin, InstallerRootsMixin):
    GAME_KEYS = ('version', 'description', 'artwork', 'asset', 'external_id', 'itch_cave_id', 'butler_path', 'butler_db',
                 'gog_platform', 'gog_auth_path', 'gogdl_path', 'gog_config_path', 'executable_candidates', 'launch_backend',
                 'catalog_id', 'catalog_provider', 'catalog_source_id', 'dlcs', 'wrapper_dir', 'compat_tool', 'prefix',
                 'flatpak_app_id', 'flatpak_remote', 'flatpak_preinstalled', 'checksum', 'release_url', 'umu_gameid', 'store',
                 'release_store', 'content_kind', 'emulator', 'languages', 'language_count', 'multi_language', 'has_dlc', 'all_dlcs',
                 'dlc_count', 'bonuses', 'bonus_count', 'has_bonus', 'release_group', 'source_added_at', 'origin_source',
                 'coop', 'multiplayer', 'source_identity', 'onlinefix_profile', 'steam_shortcut_recipe', 'steam_direct_shortcut', 'trial')
    WINDOWS_EXT = ('.exe', '.msi', '.bat', '.cmd')

    def _game(self, item, executable, install_dir=None):
        game = {'id': safe_id(item['id']), 'title': item.get('title') or item['id'], 'executable': str(executable),
                'runner': item.get('runner') if item.get('runner') in {'native', 'wine', 'proton', 'umu'} else 'native',
                'source': item.get('provider', 'unknown')}
        for k in self.GAME_KEYS:
            if item.get(k) is not None:
                game[k] = item[k]
        if install_dir:
            game['install_dir'] = str(install_dir)
        return game

    def _apply_runner_preferences(self, game):
        """Settings › Runner/Proton préférés for direct installs too (HTTP, GitHub, Gitea,
        manifest…), not only torrents. Same rule as the torrent pipeline: preferences only
        choose how *Windows* executables run; a Linux-native binary is never forced into
        Wine/Proton. A Windows .exe can never run with the 'native' runner."""
        if game.get('launch_backend') in ('flatpak', 'butler'):
            return
        if not str(game.get('executable') or '').lower().endswith(self.WINDOWS_EXT):
            return
        cfg = (self.settings.get() if self.settings else {}) or {}
        preferred = str(cfg.get('preferred_runner') or 'auto')
        if preferred in ('wine', 'proton', 'umu'):
            game['runner'] = preferred
        elif game.get('runner') == 'native':
            game['runner'] = 'proton'
        if game.get('runner') in ('proton', 'umu') and not game.get('compat_tool'):
            pc = str(cfg.get('preferred_compat') or 'auto')
            if pc != 'auto' and self.compat:
                try: tools=self.compat.discover() or []
                except Exception: tools=[]
                picked=next((x for x in tools if str(x.get('path') or '') == pc),None)
                if picked:game['compat_tool']=str(picked.get('path') or '')

    def _stage(self, game):
        # Detect Online-Fix only from files already present after extraction/install.
        # LinuxRuleZ remains untouched because its Linux release is already configured.
        try:
            from .onlinefix_compat import staged_profile;game=staged_profile(game,getattr(self,'logs',None))
            from .package_origin import stamp;game=stamp(game,getattr(self,'logs',None))   # The edition its files make
            from .launch_data import stamp as launch_args;game=launch_args(game,getattr(self,'logs',None))   # launch_data.of's arguments
        except Exception as ex:
            if getattr(self,'logs',None):self.logs.add('warning',f"détection Online-Fix: {ex}")
        try:
            from .linuxrulez_steam_recipe import apply_linuxrulez_steam_recipe
            game,_=apply_linuxrulez_steam_recipe(game,getattr(self,'logs',None))
        except Exception as ex:
            if getattr(self,'logs',None):self.logs.add('warning',f"recette Steam LinuxRuleZ: {ex}")
        try:
            # A first installation follows the user's preferred language when the game has a setting GameDeck recognises.
            from .game_language_preference import apply_preferred_language
            apply_preferred_language(game,self.library.get(game.get('id')) is not None,self.settings,getattr(self,'user',None),getattr(self,'logs',None))
        except Exception as ex:
            if getattr(self,'logs',None):self.logs.add('warning',f"langue préférée: {type(ex).__name__}")
        previous=self.library.get(game.get('id'))
        # The day it came here, kept through its updates: « Installé le … » where no version can be said
        game['installed_at']=int((previous or {}).get('installed_at') or game.get('installed_at') or time.time())
        self.library.add(game)
        # Adopted shortcuts are owned by the user/Steam. Updating their files must never
        # rewrite the shortcut target/start-dir or replace it with a GameDeck wrapper.
        external_shortcut=bool(game.get('adopted_shortcut') or game.get('adopted_external') or game.get('launch_backend')=='steam-shortcut')
        try:
            staged = None if game.get('steam_native_link') or external_shortcut else (self.steam.stage(game) if self.steam else None)
        except Exception:
            # The launcher could not be written (full or read-only disk) and the installation is reported as failed:
            # the game must not stay in the library as if installed — it did, with no launcher.
            self.library.remove(game['id']) if previous is None else self.library.add(previous)
            raise
        if staged:
            self.library.merge(game['id'], {'steam_launcher': staged.get('launcher'), 'steam_desktop': staged.get('desktop')})
            game = self.library.get(game['id']) or game
        return game, staged
