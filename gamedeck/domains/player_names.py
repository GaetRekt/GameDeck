"""The player's name chosen in GameDeck, applied to the games that keep one (see core.player_profiles).

The name is the setting « Pseudo dans les jeux » when it is filled, else one word drawn from the name Steam shows —
the interface tells it when the plugin loads, the backend never asks Steam. Both are kept in a small file of the
user's, which the launch helper of a shortcut reads (it cannot read the settings in root mode).
"""
from ..core import player_profiles as profiles
from ..core.redaction import redact_text


def state(app):
    return profiles.read_state(app.home)


def _games(app):
    try:
        rows = app.library.list()
    except Exception:
        return []
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _association_prefixes(app, game_id=None):
    """The private prefixes of the CB Launcher associations (of one game, or of all): `[path]`, [] when none."""
    if getattr(app, '_community_mutation_lock', None) is None:
        return []
    try:
        from ..core.community_access import service_for
        from ..core import community_join_cb as cb
        service, out = service_for(app), []
        for pid, saved in sorted(service.cb._state().items()):
            if not isinstance(saved, dict) or saved.get('launcher_id') != 'cb-launcher' or (game_id is not None and game_id not in (pid, saved.get('game_id'))):
                continue
            if cb.owns(service, pid):
                out.append(cb._properties(service, pid).parents[2] / 'prefix')
        return out
    except Exception:
        return []


def ensure_all(app, only=None):
    """Applies the kept name to every installed game that keeps a profile (or to one game and its associations)."""
    kept = state(app)
    if not kept.get('name'):
        return []
    done, ctx = [], getattr(app, 'user', None)
    games = _games(app)
    for game in games:
        if only is None or game.get('id') == only:
            done += profiles.ensure(game, kept['name'], kept['explicit'], ctx, getattr(app, 'home', None))
    folder = profiles.base_active(games)  # CoD4X reads the base game's profiles too: one name for both
    for prefix in _association_prefixes(app, only):
        done += profiles.ensure_association(prefix, kept['name'], kept['explicit'], ctx, folder)
    if done:
        try:
            app.logs.add('info', f'pseudo : {len(done)} fichier(s) de profil mis à jour')
        except Exception:
            pass
    return done


def apply(app, shown=None, account_id=0):
    """Keeps the name again from the setting (and from the name Steam shows when the interface gives it), and applies
    it at once when it was chosen. Returns `{'ok', 'name', 'explicit'}`; never raises."""
    try:
        before = state(app)
        auto = profiles.from_shown(shown, account_id) if isinstance(shown, str) and shown.strip() else before.get('auto', '')
        chosen = profiles.clean(app.settings.get().get('player_name'))
        after = {'name': chosen or auto, 'explicit': bool(chosen), 'auto': auto}
        if after != before:
            profiles.write_state(app.home, chosen, auto, getattr(app, 'user', None))
        # A name chosen in the settings is applied at once. The one drawn from Steam's waits for a launch (the helper of
        # the shortcut, the choice of a mode): the player may still choose theirs before a profile is made under it.
        if after['explicit']:
            ensure_all(app)
        return {'ok': True, 'name': after['name'], 'explicit': after['explicit']}
    except Exception as exc:
        try:
            app.logs.add('warning', f'pseudo : {redact_text(exc)}')
        except Exception:
            pass
        return {'ok': False, 'name': '', 'explicit': False}


def before_mode(app, game_id):
    """Once a mode was chosen for a game or for a launcher association: the game's profile and the association's."""
    try:
        target = game_id
        if isinstance(game_id, str) and game_id.startswith('community-') and getattr(app, '_community_mutation_lock', None) is not None:
            from ..core.community_access import service_for
            saved = service_for(app).cb._state().get(game_id)
            target = saved.get('game_id') if isinstance(saved, dict) else None
        return ensure_all(app, target) if isinstance(target, str) and target else []
    except Exception:
        return []

