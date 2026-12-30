"""« Jouer » by GameDeck when a game's Windows components are still to install: they run first, in the background.

The components ran inside the call (DirectX or a redistributable up to a quarter of an hour each, .NET 4.8 up to forty
minutes); the interface gave up after a minute and said « Le jeu n'a pas pu démarrer », then the game opened minutes later
by itself. A second press ran the same installers again in the same prefix. The call now answers at once that the game
is being prepared; the components then the game run in one worker per game, and the screen says the preparation as it
does for a start from Steam (``windows_deps_working``).
"""
import threading

from .i18n import tr
from .redaction import redact_text

_LOCK = threading.Lock()
_PREPARING = set()


def counts(result):
    """Whether a start counts for the « did not start the last three times » rule: only when a process was started.
    A drive unplugged, a program or a Proton missing start nothing, and say so themselves."""
    return bool(result.get('ok') or result.get('pid'))


def record(app, catalog_id, result):
    if isinstance(result, dict) and counts(result):
        app.catalog.record_launch(catalog_id, bool(result.get('ok')))


def preparing(catalog_id):
    with _LOCK:
        return catalog_id in _PREPARING


def _answer(game, again=False):
    title = str(game.get('title') or '')
    return {'ok': True, 'preparing': True, 'already': again, 'windows_deps': {'pending': True},
            'message': tr(f'Installation des composants Windows de {title}, puis lancement', f'Installing the Windows components of {title}, then starting it')}


def start_after_prerequisites(app, catalog_id, game):
    """Starts the worker (or finds the one already running) and answers at once."""
    with _LOCK:
        if catalog_id in _PREPARING:
            return _answer(game, True)
        _PREPARING.add(catalog_id)
    try:
        threading.Thread(target=_run, args=(app, catalog_id, game), name='gd-launch-prerequisites', daemon=True).start()
    except Exception:
        with _LOCK:
            _PREPARING.discard(catalog_id)
        raise
    return _answer(game)


def _run(app, catalog_id, game):
    gid = str(game.get('id') or '')
    try:
        from . import windows_deps, windows_deps_working as working
        try:
            items = windows_deps.detect(game.get('install_dir'), executable=game.get('executable'))
            working.begin(app.home, game, items or [{}])
        except Exception:
            pass
        try:
            app.install_catalog_windows_deps(catalog_id)
        except Exception as ex:
            app.logs.add('warning', f'prérequis Windows {catalog_id}: {redact_text(ex)}')
        result = app.launcher.launch(app.library.get(gid) or game)
        record(app, catalog_id, result)
    except Exception as ex:
        app.logs.add('error', f'launch {catalog_id}: {redact_text(ex)}')
    finally:
        with _LOCK:   # first: a notice that cannot be taken away must never leave the game « being prepared » for good
            _PREPARING.discard(catalog_id)
        try:
            from .windows_deps_working import end
            end(app.home, gid) if gid else None
        except Exception:
            pass
