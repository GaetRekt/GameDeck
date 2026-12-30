"""Standalone community clients: the third owner of associations, beside `cb` and `plutonium`.

An association links a client and a content (`standalone:openra:ra`), never a library game. « Installer » starts a
background acquisition into the private space; once the client is placed, the association is recorded and the
existing shortcut cycle (claim, set, remove, orphans) applies unchanged. The shortcut runs
`community_standalone_start.py`, which reads the recipe in the local table again before it starts anything.
"""
import re
from pathlib import Path

from . import community_standalone_cncnet as cncnet
from . import community_standalone_job as job
from . import community_standalone_recipes as recipes
from .community_profiles import pair_id
from .runners import find_executable
from .i18n import tr

STEPS = {'openra': 'community_standalone_openra', 'odamex': 'community_standalone_odamex', 'cncnet': 'community_standalone_cncnet',
         'oldunreal': 'community_standalone_oldunreal', 'toontown': 'community_standalone_toontown'}


def _steps(launcher):
    from importlib import import_module
    return import_module('.' + STEPS[launcher], __package__)


class CommunityStandaloneService:
    def __init__(self, app, store, lock, mutation_lock, read_state):
        self.app, self.store, self.lock, self.mutation_lock, self._state = app, store, lock, mutation_lock, read_state

    def _profile(self, launcher_id):
        return next((p for p in recipes.STANDALONE_PROFILES if p['id'] == launcher_id), None)

    def _space(self, pid):
        return job.space_of(self.app.dependencies.tools, pid)

    def candidates(self, profile):
        state, rows = self._state(), []
        for recipe in recipes.contents(profile['id']):
            gid = recipes.game_id(recipe['key']); pid = pair_id(profile['id'], gid)
            saved = state.get(pid) if isinstance(state.get(pid), dict) else None
            placed = bool(saved) and job.present(self._space(pid), recipe)
            running = job.state(pid)
            online = _steps(recipe['launcher']).online() if recipe['launcher'] in ('cncnet', 'toontown') and placed else None   # installed only: no network for a row to install
            rows.append({'game_id': gid, 'title': recipe['title'], 'ready': True, 'standalone': True, 'associated': placed, 'online': online,
                         'pair_id': pid, 'game_version': '', 'client_version': recipe['version'],
                         'size': recipe.get('shown_size') or recipe['size'] + sum(e[2] for e in recipe.get('extras', ())), 'job': running, 'join': placed and bool(recipe.get('directory')),
                         'input_recipe': recipe['input'] if placed else None,
                         'ready_reason': tr('Installé, prêt à jouer.', 'Installed, ready to play.') if placed
                         else tr('Rien d’autre à posséder : « Installer » télécharge le client.', 'Nothing else to own: “Install” downloads the client.')
                         + (tr(' Il accepte pour vous les conditions d’Epic Games : ', ' It accepts Epic Games’ terms for you: ') + recipe['terms'] if recipe.get('terms') else '')
                         + (tr(' Pour jouer, il faut un compte (gratuit), à créer sur le site du jeu ; il se saisit dans la fenêtre du launcher.', ' To play, an account is needed (free), to create on the game’s site; it is typed in the launcher’s window.') if recipe.get('account') else '')})
        return rows

    def configure(self, game_id):
        recipe = recipes.content_of(game_id)
        profile = self._profile(recipe['launcher'])
        if not profile:
            raise ValueError(tr('Profil de configuration non disponible', 'Configuration profile unavailable'))
        pid = pair_id(profile['id'], game_id)
        if not isinstance(self._state().get(pid) or {}, dict):
            raise ValueError(tr('Association invalide ; fichier préservé', 'Invalid association; file preserved'))
        manager = self.app.dependencies

        def finish(space):
            try:   # the name GameDeck uses for CoD: chosen in the settings, else drawn from the name Steam shows
                from .player_profiles import clean, read_state
                name = clean(self.app.settings.get().get('player_name')) or str(read_state(self.app.home).get('name') or '')
            except Exception:
                name = ''
            extra = {'proton': cncnet.tool(getattr(self.app, 'compat', None))} if recipe['kind'] == 'umu' else {}
            _steps(recipe['launcher']).prepare(manager, space, name, recipe, **extra)
            with self.mutation_lock, self.lock, self.store.lock:
                state = self._state(); old = state.get(pid) if isinstance(state.get(pid), dict) else {}
                state[pid] = {'launcher_id': profile['id'], 'game_id': game_id, 'standalone': True, 'content': recipe['key'],
                              'version': recipe['version'], 'shortcuts': old.get('shortcuts') or {}, 'pending_shortcuts': old.get('pending_shortcuts') or {}}
                self.store.save(state)
        started = job.start(manager, recipe, pid, finish)
        return {'ok': True, 'pair_id': pid, 'state': 'installing' if started['state'] == 'running' else started['state'],
                'launcher': profile['name'], 'job': started}

    def job(self, pid):
        if not isinstance(pid, str) or not re.fullmatch(r'community-[0-9a-f]{24}', pid):
            raise ValueError(tr('Association invalide', 'Invalid association'))
        return {'ok': True, 'pair_id': pid, **job.state(pid)}

    def cancel(self, pid):
        self.job(pid)
        return job.cancel(pid)

    def runtime_game(self, pid, account_id=None):
        saved = self._state().get(pid)
        if not isinstance(saved, dict) or not saved.get('standalone'):
            raise ValueError(tr('Association introuvable', 'Association not found'))
        recipe = recipes.content(saved.get('content'))
        profile = self._profile(saved.get('launcher_id'))
        if not profile or pair_id(profile['id'], recipes.game_id(recipe['key'])) != pid:
            raise ValueError(tr('Association invalide', 'Invalid association'))
        space = self._space(pid)
        if not job.present(space, recipe):
            raise ValueError(tr('Client absent de son espace : le réinstaller depuis l’écran Launchers', 'Client missing from its space: install it again from the Launchers screen'))
        app_id = (saved.get('shortcuts') or {}).get(str(account_id)) if account_id is not None else None
        if recipe['kind'] == 'umu':   # a Windows client: Steam's shortcut runs it through UMU in its private prefix
            return {'id': pid, 'community_pair_id': pid, 'title': recipe['title'] + ' · ' + profile['name'], 'runner': 'umu',
                    'install_dir': str(space / 'TS'), 'executable': str(space / recipe['marker']), 'prefix': str(space / 'pfx'),
                    'umu_gameid': cncnet.GAMEID, 'store': 'none', 'compat_tool': cncnet.tool(getattr(self.app, 'compat', None)) or None,
                    'steam_appid': app_id}
        from . import community_standalone_start as start
        python = find_executable('python3', self.app.dependencies.home) or '/usr/bin/python3'
        title = recipe['title'] if recipe['title'] == profile['name'] else recipe['title'] + ' · ' + profile['name']   # Never « Toontown Rewritten · Toontown Rewritten »
        return {'id': pid, 'community_pair_id': pid, 'title': title, 'runner': 'native',
                'install_dir': str(space), 'executable': str(python), 'steam_appid': app_id,
                'launch_data_arguments': ['-I', str(Path(start.__file__)), '--space', str(space), '--content', recipe['key']]}

    def payload(self, pid, account_id):
        derived = self.runtime_game(pid, account_id)
        recipe = recipes.content(self._state()[pid]['content'])
        return {**self.app.steam.payload(derived), 'pair_id': pid, 'account_id': account_id, 'client_version': recipe['version'],
                'client_version_state': 'verified-local', 'input_recipe': recipe['input'], 'standalone': True,
                'card': {'title': recipe['title'], 'client': self._profile(recipe['launcher'])['name'], **_steam_game(recipe['key'])}}



def _steam_game(key):
    """A content that is a Steam game (Unreal Tournament) wears that game's official pictures."""
    from .artwork_fit import STANDALONE_STEAM
    return {'steam_appid': STANDALONE_STEAM[key]} if key in STANDALONE_STEAM else {}
