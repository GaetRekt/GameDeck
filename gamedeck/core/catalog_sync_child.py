"""The catalogue's heavy work in a fresh interpreter, whose memory leaves with it.

A source refresh (51 194 releases) left the backend at 541 MB ten minutes after, against 232 before:
CPython keeps its small objects in 256 KiB arenas it hands back only when entirely empty, and a merge leaves a few
objects alive in each. The allocator cannot be changed for GameDeck alone — the backend is a fork of Decky's
PluginLoader. So the synchronisation runs in a child process (the system's Python, standard library only) that reads
the source, merges, puts `catalog.json` and its index in place together (`catalog_publication`), and exits; the
backend only reads the index. What else needs the whole catalogue is done the same way, on an order (`catalog_apart`).

Protocol, one JSON object per line on the child's stdout: `progress` (the job's own patches), `merge` (the child
needs the backend's catalogue lock: it waits for one line on stdin, sent once the backend holds it; `publish` when it
is to put the files in place), `merged` (the lock can go; `published`, and `library`: what the backend must change in
its library), then `result` or `error`. A child that cannot start (no usable Python, import error) leaves the
work to be done in process as before; one that fails later reports its error and the previous catalogue stays.

The child does not outlive the backend: it is stopped with it (`stop_children`), the system stops it when the backend
is killed, and a second synchronisation waits for the end of the first (`_alone`). Stopped at any moment it leaves
the catalogue in use whole; what it had prepared beside is removed.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from .i18n import tr
from .process_priority import background_command

ROOT = Path(__file__).resolve().parents[2]
PYTHONS = ('/usr/bin/python3', '/usr/local/bin/python3')
DEADLINE = 45 * 60
ORDER = '='          # in place of a provider: the work is read from stdin
ALONE_S = 20.0
STOP_S = 1.0
ENTRY = ('gamedeck.core.catalog_sync_child', 'child_main')   # module and function the child runs (tests point it elsewhere)
_python = None


def _say(event, **fields):
    sys.stdout.write(json.dumps({'event': event, **fields}, default=str) + '\n'); sys.stdout.flush()


def _with_the_backend(path, downloads=None):
    """Stopped with the backend, even one killed before it could stop anything; what was prepared is removed."""
    def leave(*_):
        try:
            for old in path.parent.glob(f'{path.name}.next-{os.getpid()}*'):old.unlink()
            if downloads is not None:shutil.rmtree(downloads, ignore_errors=True)
        finally:os._exit(143)
    try:signal.signal(signal.SIGTERM, leave)
    except ValueError:return     # not the main thread (tests)
    try:
        import ctypes
        ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGTERM, 0, 0, 0)     # PR_SET_PDEATHSIG
    except Exception:return
    if os.environ.get('GAMEDECK_PARENT') not in (None, str(os.getppid())):leave()     # it ended before that


def _alone(runtime_dir):
    """The one synchronisation at a time, kept for the life of this process: a second one waits for the first to end
    (a backend that was reloaded), and gives up after `ALONE_S`."""
    import fcntl
    runtime_dir.mkdir(parents=True, exist_ok=True)
    held = open(runtime_dir / 'catalog-sync.lock', 'w')
    limit = time.monotonic() + ALONE_S
    while True:
        try:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return held
        except OSError:
            if time.monotonic() >= limit:raise RuntimeError(tr('Une synchronisation est déjà en cours', 'A synchronisation is already running')) from None
            time.sleep(.1)


def _lock(publish=False):
    _say('merge', publish=publish)
    if not sys.stdin.readline().strip():
        raise RuntimeError(tr('Synchronisation abandonnée : le Catalogue ne répond plus', 'Synchronisation abandoned: the Catalog no longer answers'))


def _unlock(published=False, library=()):
    _say('merged', published=published, library=list(library))


def child_main(argv):
    """`<settings_dir> <runtime_dir> <home> <provider id | * | ORDER>` — runs in the child interpreter."""
    import asyncio
    settings_dir, runtime_dir, home, target = Path(argv[0]), Path(argv[1]), Path(argv[2]), argv[3]
    from .secure_fetch_dirs import configure_download_dir, folder_of
    downloads = folder_of(runtime_dir / 'catalog-cache', os.getpid()) if target != ORDER else None
    _with_the_backend(settings_dir / 'catalog.json', downloads)
    alone = _alone(runtime_dir) if target != ORDER else None
    from .catalog import CatalogService
    from .library import Library
    from .logs import LogBuffer
    from .user_context import UserContext
    from ..providers.manager import ProviderManager
    if downloads is not None:configure_download_dir(downloads)
    logs = LogBuffer(path=settings_dir / 'logs' / 'gamedeck.log')
    user = UserContext(home).activate()
    providers = ProviderManager(settings_dir, home, logs, user)
    catalog = CatalogService(settings_dir / 'catalog.json', providers, Library(settings_dir / 'library.json', home), logs)
    providers.catalog_info = catalog.info; providers.catalog = catalog
    if target == ORDER:
        _say('started')
        return _obey(catalog, json.loads(sys.stdin.readline()))
    from .catalog_publication import Publication
    providers.load()   # the backend loads its sources after construction too (« Provider not found »)
    publication, merge = Publication(catalog, _lock, _unlock), catalog._merge_locked

    def merge_and_publish(groups, health, total_rows, previous=None):
        return publication.carry_out(lambda first: merge(groups, health, total_rows, previous if first else None))
    catalog._merge_locked = merge_and_publish
    _say('started')
    progress = lambda patch: _say('progress', patch=dict(patch or {}))
    if target == '*':
        result = asyncio.run(catalog.sync(progress=progress))
        if isinstance(result, dict) and result.get('ok') is not False:
            progress({'phase': 'updates', 'current': tr('Recherche des mises à jour', 'Looking for updates')})
            from .catalog_watch import CatalogAvailabilityWatch
            result['updates'] = catalog.updates()
            result['availability_hits'] = CatalogAvailabilityWatch(settings_dir / 'catalog-watch.json').refresh(catalog)
    else:
        result = asyncio.run(catalog.sync_provider(target, progress=progress))
    shutil.rmtree(downloads, ignore_errors=True)
    _say('result', result=result)
    del alone


def _obey(catalog, order):
    """One order of the backend: `index` (make the index of the catalogue as it is) or `write` (a method that
    writes the catalogue)."""
    from .redaction import redact_text
    try:
        if order['do'] == 'index':
            result = _make_index(catalog)
        else:
            from .catalog_publication import Publication
            kwargs = dict(order.get('kwargs') or {})
            if order['name'] == 'cleanup_stale':kwargs['progress_cb'] = lambda **patch: _say('progress', patch=patch)
            method, touched = getattr(catalog, order['name']), order.get('touched')
            catalog._touched = None if touched is None else set(touched)
            result = Publication(catalog, _lock, _unlock).carry_out(lambda _first: method(*order.get('args') or (), **kwargs))
        _say('result', result={'value': result})
    except Exception as exc:
        _say('error', text=redact_text(exc) or type(exc).__name__)


def _make_index(catalog):
    """The index of the catalogue file as it is, from the file; again when it changed meanwhile."""
    catalog._schedule_index_build = lambda _cache: None
    for _ in range(3):
        if catalog._index_current():return True
        catalog._rc = None
        for kept in ('_found', '_sessions'):catalog.__dict__.pop(kept, None)      # read again from the disk
        cache = catalog._read_cache()
        if not cache.get('key'):return False
        catalog._build_index_now('-'.join(str(x) for x in cache['key']), cache)
        catalog._idx_key = None
    return bool(catalog._index_current())


def _interpreter():
    """The system's Python 3.10 or newer, checked once; '' when there is none."""
    global _python
    if _python is None:
        _python = ''
        for path in PYTHONS:
            try:
                done = subprocess.run([path, '-c', 'import sys;print(sys.version_info>=(3,10))'], capture_output=True, text=True, timeout=20)
            except (OSError, subprocess.SubprocessError):
                continue
            if done.returncode == 0 and done.stdout.strip() == 'True':
                _python = path; break
    return _python


class Unavailable(Exception):
    """The child could not start: the caller runs the synchronisation in process, as before."""


class Interrupted(RuntimeError):
    """The plugin stops: so did the child."""


_CHILDREN_GUARD = threading.Lock()


def _start(app, target):
    """The child process, known to `stop_children` before anything else can happen."""
    python = _interpreter()
    if not python:
        raise Unavailable('Python du système introuvable')
    code = f'import sys;sys.path.insert(0,{str(ROOT)!r});from {ENTRY[0]} import {ENTRY[1]} as main;main(sys.argv[1:])'
    env = {key: value for key, value in os.environ.items() if not key.startswith('PYTHON')}
    env['GAMEDECK_PARENT'] = str(os.getpid())
    with _CHILDREN_GUARD:
        if getattr(app, '_catalog_children_stopped', False):raise Interrupted('stopping')
        try:
            # behind the game a player starts meanwhile, for the processor and the disk
            proc = subprocess.Popen(background_command([python, '-c', code, str(app.settings_dir), str(app.runtime_dir), str(app.home), target]),
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=str(ROOT))
        except OSError as exc:
            raise Unavailable(str(exc)) from exc
        proc.gd_target = target
        app._catalog_children = [*getattr(app, '_catalog_children', ()), proc]
    return proc


def signal_children(app):
    """The plugin stops: no other child is started, and those that run are told to end. Never waits."""
    with _CHILDREN_GUARD:
        app._catalog_children_stopped = True
        children = list(getattr(app, '_catalog_children', ()))
    for proc in children:
        try:proc.terminate()
        except OSError:pass
    return len(children)


def hold_sync(app):
    """A game starts: the reading of the sources is told to end, as when the plugin stops, one still to begin does not — an order that
    writes the catalogue goes to its end. Never waits; whether something was held."""
    thread = getattr(app, '_catalog_sync_thread', None)
    with _CHILDREN_GUARD:
        children = [x for x in getattr(app, '_catalog_children', ()) if getattr(x, 'gd_target', ORDER) != ORDER]
        held = bool(children) or bool(thread and thread.is_alive())
        if held:app._catalog_sync_held = True
    for proc in children:
        try:proc.terminate()
        except OSError:pass
    return held


def stop_children(app, patience=None):
    """`signal_children`, then the end of each — by force when it does not come."""
    children = list(getattr(app, '_catalog_children', ()))
    signal_children(app)
    limit = time.monotonic() + (STOP_S if patience is None else patience)
    for proc in children:
        try:proc.wait(timeout=max(.05, limit - time.monotonic()))
        except subprocess.TimeoutExpired:proc.kill()
    return len(children)


def _end(proc, app):
    """The child's end, asked for then forced, and what one that ended otherwise than by itself had prepared."""
    for ask, patience in ((proc.terminate, 2), (proc.kill, 5)):
        if proc.poll() is not None:break
        try:
            ask(); proc.wait(timeout=patience)
        except (OSError, subprocess.TimeoutExpired):pass
    if proc.returncode:
        try:
            from .catalog_publication import sweep
            from .secure_fetch_dirs import remove_left_folders
            sweep(Path(app.settings_dir) / 'catalog.json'); remove_left_folders(Path(app.runtime_dir) / 'catalog-cache')
        except OSError:pass


def run_in_child(app, target, progress, lock, order=None, ready=None, done=None):
    """Run the synchronisation of `target` (a provider id, or '*' for every source) in a child process — or `order`.

    `lock` is the backend's catalogue lock, held from the child's `merge` line to its `merged` line; `ready(publish)`
    is called once it is held (what it raises ends the work), `done()` when the new catalogue is in place, before the
    lock goes. Returns the child's result; raises Unavailable when it cannot start, RuntimeError when it failed after
    starting."""
    after = tr('Mise à jour du catalogue reprise après la partie', 'Catalog update taken up again after the game')
    if target == '*' and getattr(app, '_catalog_sync_held', False):raise Interrupted(after)
    proc = _start(app, target)
    errors = []
    threading.Thread(target=lambda: errors.extend(proc.stderr.read().splitlines()[-20:]), daemon=True).start()
    timer = threading.Timer(DEADLINE, proc.kill); timer.daemon = True; timer.start()
    started, result, held, failure = False, None, False, ''
    try:
        if order is not None:
            try:proc.stdin.write(json.dumps(order, default=list) + '\n'); proc.stdin.flush()
            except OSError:pass            # it could not start: said below
        for line in proc.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            event = message.get('event')
            if event == 'started':
                started = True
            elif event == 'progress' and progress:
                try: progress(message.get('patch') or {})
                except Exception: pass
            elif event == 'merge':
                lock.acquire(); held = True
                if ready is not None:ready(bool(message.get('publish')))
                try:proc.stdin.write('go\n'); proc.stdin.flush()
                except OSError:pass        # it ended meanwhile: its output ends too
            elif event == 'merged' and held:
                if message.get('published', True):
                    _after_merge(app, sources=order is None)
                    if done is not None:done()
                _library_changes(app, message.get('library'))
                lock.release(); held = False
            elif event == 'result':
                result = message.get('result')
            elif event == 'error':
                failure = str(message.get('text') or 'error')
        proc.wait(timeout=60)
    finally:
        timer.cancel()
        _end(proc, app)
        if held:
            _after_merge(app, sources=order is None); lock.release()
        for pipe in (proc.stdin, proc.stdout):
            try:pipe.close()
            except OSError:pass
        with _CHILDREN_GUARD:app._catalog_children = [x for x in getattr(app, '_catalog_children', ()) if x is not proc]
    if getattr(app, '_catalog_children_stopped', False) and not isinstance(result, dict):
        raise Interrupted(tr('Synchronisation interrompue par arrêt du Catalogue', 'Synchronisation interrupted: the Catalog is shutting down'))
    if order is None and getattr(app, '_catalog_sync_held', False) and not isinstance(result, dict):
        raise Interrupted(after)
    if not started:
        raise Unavailable('; '.join(errors[-3:]) or f'code {proc.returncode}')
    if failure:
        raise RuntimeError(failure)
    if not isinstance(result, dict):
        raise RuntimeError('Synchronisation interrompue' + (f' : {errors[-1][:300]}' if errors else ''))
    return result


def run_order(app, order, progress=None, lock=None, ready=None, done=None):
    """An order of `catalog_apart`, and its answer."""
    return run_in_child(app, ORDER, progress, lock or app.catalog.store.lock, order=order, ready=ready, done=done).get('value')


def sync_in_child(app, target, progress):
    """The synchronisation in a child interpreter when the plugin asks for it (`catalog_sync_in_child`); None when it
    cannot start there, and the caller runs it in process as before."""
    if not getattr(app, 'catalog_sync_in_child', False):
        return None
    try:
        return run_in_child(app, target, progress, app.catalog.store.lock)
    except Unavailable as exc:
        try:
            from .redaction import redact_text
            app.logs.add('warning', f'synchronisation dans le backend : processus séparé indisponible ({redact_text(exc)})')
        except Exception:
            pass
        return None


def _after_merge(app, sources=True):
    """The child put `catalog.json` and its index in place: the backend forgets what it had read of the previous one
    and of what is kept beside it."""
    def beside():
        for name in ('_found', '_sessions'):
            state = app.catalog.__dict__.get(name)
            if state is not None:
                with state['lock']:state['games'] = None
    for step in (app.catalog.drop_read_cache, beside, *((app.providers.load,) if sources else ())):
        try: step()
        except Exception: pass


def _library_changes(app, changes):
    """What the child's work changes of the library, made here: `library.json` has one writer."""
    for change in changes or ():
        try:
            name, args = change
            if name in ('merge', 'add', 'remove', 'update', 'remap_catalog_ids'):getattr(app.library, name)(*args)
        except Exception as exc:
            try:
                from .redaction import redact_text
                app.logs.add('error', f'catalog library migration pending: {redact_text(exc)}')
            except Exception:pass
