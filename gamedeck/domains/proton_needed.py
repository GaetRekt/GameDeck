"""GameDeck installs by itself the Proton a game's fix needs.

A console with GE-Proton11-12 and nothing else: Terraria and Castle Crashers 3.0, whose 32-bit fix stops with every
Proton 11, could only be told « installe Proton 10.0 ».

When a game that has just been installed carries such a fix and none of the Protons measured to start it is there
(UMU-Proton 10, Steam's Proton 10), UMU-Proton-10.0-4 is installed — the very build measured on a console, by
the verified installation GameDeck already had for GE-Proton (SHA-512, its own folder under `compatibilitytools.d`,
nothing replaced). Not the newest GE-Proton 10: GE-Proton10-34 was installed first, and stopped both games in a few
seconds. The same is done when such a game stops at its start. Once the tool is there, the launchers of the games
that wait for it are rewritten: the next start takes it.

Nothing is installed for a game whose Proton the player chose, nor twice in the same half hour after a failure. When
the download cannot start, the « arrêt anormal » window keeps its sentence and Steam's own « Proton 10.0 » button.

The same for a console that has none at all (every plugin is meant to work on CachyOS, SteamOS and Bazzite and to
install its own prerequisites): a Windows game run by UMU with no `umu-run`, or by Proton
with no compatibility tool installed (a fresh Bazzite or CachyOS without Steam's own Proton), gets UMU or UMU-Proton 10
fetched by GameDeck — rootless, in its own folders, verified as above — instead of failing with « umu-run not
installed » / « No Proton compatibility tool selected ».
"""
import time

from ..core.redaction import redact_text
from ..core.i18n import tr

TOOL = 'proton-umu-10'
UMU = 'umu'
NAMES = {TOOL: 'UMU-Proton 10', UMU: 'UMU'}
AGAIN_AFTER = 1800
BUSY = ('starting', 'installing')
INSTALLING = ('GameDeck installe « {name} » pour ce jeu (suivi dans le centre d’opérations) ; '
              'le relancer une fois l’installation terminée : il le prendra seul.')
INSTALLING_EN = ('GameDeck is installing “{name}” for this game (followed in the operations centre); '
                 'start it again when it is done: it will pick it by itself.')


def missing(app, game):
    """The game's fix needs one of the Protons measured to start it, GameDeck chooses its tool, and none is installed
    — or the ones installed failed for this game."""
    from ..core.proton_generation import library_stops, measured_fit
    if not isinstance(game, dict) or game.get('runner') != 'proton':
        return False
    tools = app.compat.discover()
    default = str(tools[0].get('path') or '') if tools else ''
    chosen = str(game.get('compat_tool') or '')
    if chosen and chosen != default:
        return False        # the player's own choice
    return library_stops(game) and not measured_fit(game, tools)


def runtime_missing(app, game):
    """What a Windows game's runner needs and the console does not have at all: 'umu', TOOL, or ''."""
    if not isinstance(game, dict):
        return ''
    try:
        if game.get('runner') == 'umu':
            from ..core.launch import find_executable
            return '' if find_executable('umu-run', getattr(app, 'home', None)) else UMU
        if game.get('runner') == 'proton' and not game.get('compat_tool') and not app.compat.discover():
            return TOOL
    except Exception:
        return ''
    return ''


def needed(app, game):
    """The tool to fetch for this game, or ''."""
    return TOOL if missing(app, game) else runtime_missing(app, game)


def _stops(game):
    from ..core.proton_generation import library_stops
    return library_stops(game)


def ensure(app, game):
    """Starts the installation when it is missing. Returns True while it runs (started now or before)."""
    tool = ''
    try:
        tool = needed(app, game)
        if not tool:
            return False
        deps = app.dependencies
        job = (deps.jobs().get('jobs') or {}).get(tool) or {}
        if job.get('phase') in BUSY:
            return True
        tried = getattr(app, '_proton_needed_at', None)
        if not isinstance(tried, dict):
            tried = app._proton_needed_at = {}
        if job.get('phase') == 'error' and time.time() - float(tried.get(tool, 0) or 0) < AGAIN_AFTER:
            return False    # it failed a moment ago: not again at every start of the game
        if not callable(getattr(deps, 'after_install_cb', None)):
            deps.after_install_cb = lambda dep_id, result: installed(app, dep_id, result)
        tried[tool] = time.time()
        waiting = getattr(app, '_proton_waiting', None)
        if not isinstance(waiting, dict):
            waiting = app._proton_waiting = {}
        waiting.setdefault(tool, set()).add(str(game.get('id') or ''))
        started = deps.start(tool, 'install')
        running = bool(started.get('ok')) or (started.get('job') or {}).get('phase') in BUSY
        app.logs.add('info' if running else 'warning',
                     f"proton: {NAMES[tool]} nécessaire à {str(game.get('title') or game.get('id') or '')[:80]} · "
                     + ('installation lancée' if running else 'installation non lancée : ' + redact_text(started.get('error') or '?')))
        return running
    except Exception as exc:
        try:
            app.logs.add('warning', f'proton: installation de {NAMES.get(tool, "Proton")} non lancée : {redact_text(exc)}')
        except Exception:
            pass
        return False


def installed(app, dep_id, result):
    """After the tool arrived: the launcher of every game that waited for it is rewritten."""
    if dep_id not in (TOOL, UMU) or not isinstance(result, dict) or not result.get('ok'):
        return 0
    done = 0
    for game in app.library.list() or []:
        try:
            if not isinstance(game, dict):
                continue
            asked = str(game.get('id') or '') in ((getattr(app, '_proton_waiting', None) or {}).get(dep_id) or ())
            if asked or (dep_id == TOOL and game.get('runner') == 'proton' and _stops(game)):
                app.restage(game)
                done += 1
        except Exception as exc:
            app.logs.add('warning', f'proton: lanceur non réécrit après {NAMES[dep_id]} : {redact_text(exc)}')
    if dep_id == TOOL or done:     # UMU installed from the components page, with no game waiting: nothing to say
        app.logs.add('info', f"proton: {str(result.get('version') or NAMES[dep_id])[:60]} installé · {done} lanceur(s) réécrit(s)")
    return done


def installed_state(app, entry, game):
    """What follows a change of a catalogue game's installed state: its Steam launcher is rewritten, and the
    Proton its fix needs is fetched when it is missing."""
    staged = app.steam.restage_catalog_if_staged(entry, game)
    if game:
        ensure(app, game)
    from .ludusavi_sync import soon
    soon(app)  # An installed or uninstalled game's prefix and saves, for Ludusavi
    return staged


def said(app, game, used=''):
    """`hint` and `proton_install` of the « arrêt anormal » window: when a Proton 10 is missing GameDeck fetches it and
    says so; Steam's own tool is only offered when that could not start."""
    from ..core.proton_generation import ADVICE, ADVICE_EN, STEAM_TOOL, advice
    try:
        tool = runtime_missing(app, game)
        if tool and ensure(app, game):     # Nothing at all to run it with — fetched, and said
            return {'hint': tr(INSTALLING.format(name=NAMES[tool]), INSTALLING_EN.format(name=NAMES[tool])), 'proton_install': 0}
        if not game or game.get('runner') != 'proton':
            return {'hint': '', 'proton_install': 0}
        hint = advice(game, app.compat.discover(), used)
    except Exception:
        return {'hint': '', 'proton_install': 0}
    if hint not in (ADVICE, ADVICE_EN):
        return {'hint': hint, 'proton_install': 0}
    return {'hint': tr(INSTALLING.format(name=NAMES[TOOL]), INSTALLING_EN.format(name=NAMES[TOOL])), 'proton_install': 0} if ensure(app, game) else {'hint': hint, 'proton_install': STEAM_TOOL}
