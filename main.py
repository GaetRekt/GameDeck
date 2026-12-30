"""Decky RPC surface with crash-safe backend bootstrap.

It deliberately keeps the RPC class alive even when GameDeckApp import,
construction or startup fails.  The frontend can therefore show the exact
backend error instead of making every panel look independently broken.
"""
import sys
import traceback
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import decky  # noqa: E402

BACKEND_VERSION = "2.2.0-rc942"
_APP_IMPORT_ERROR = ""
_APP_IMPORT_TRACE = ""
try:
    from gamedeck.app import GameDeckApp  # noqa: E402
except Exception as _exc:  # keep the Decky RPC surface alive for diagnostics
    GameDeckApp = None
    _APP_IMPORT_ERROR = f"{type(_exc).__name__}: {_exc}"
    _APP_IMPORT_TRACE = traceback.format_exc()


# Self-updater: standalone stdlib module, importable even when the gamedeck package is
# broken, so a bad update can be rolled back automatically.
try:
    from gamedeck_update import PluginUpdater  # noqa: E402
except Exception:  # pragma: no cover - older trees without the file
    PluginUpdater = None


# The RPC surface loads about a hundred modules: a mistake in any of them leaves a small class
# (gamedeck_update.recovery_plugin) that puts the previous version back and tells why.
_PACKAGE_IMPORT_ERROR = None
try:
    from gamedeck.plugin_api import PluginRpcMixin  # noqa: E402
    from gamedeck.plugin_runtime import PluginRuntimeMixin  # noqa: E402
    from gamedeck.plugin_bootstrap import PluginBootstrapMixin  # noqa: E402
except Exception as _exc:
    if PluginUpdater is None:
        raise
    _PACKAGE_IMPORT_ERROR = (f"{type(_exc).__name__}: {_exc}", traceback.format_exc())

    class PluginRpcMixin: pass
    class PluginRuntimeMixin: pass
    class PluginBootstrapMixin: pass

class Plugin(PluginBootstrapMixin, PluginRuntimeMixin, PluginRpcMixin):
    CONSTRUCT_TIMEOUT = 5.0
    PROVIDER_LOAD_TIMEOUT = 3.0
    app = None
    PLUGIN_ROOT = ROOT
    BACKEND_VERSION = BACKEND_VERSION

    @staticmethod
    def _get_plugin_updater_class():
        return PluginUpdater

    def __init__(self):
        self._unloading = False
        self._start_task = None
        self._auto_update_task = None
        self._rollback_reload_task = None
        self.updater = None
        self._update_boot = {}
        # RPC writes run in worker threads. Serialize game mutations so two quick
        # controller actions cannot restage launchers out of order.
        self._game_mutation_lock = threading.RLock()
        self._bootstrap = {
            'version': BACKEND_VERSION,
            'ready': False,
            'stage': 'import-error' if _APP_IMPORT_ERROR else 'created',
            'error': _APP_IMPORT_ERROR,
            'traceback': _APP_IMPORT_TRACE,
        }

    @staticmethod
    def _get_app_class():
        return GameDeckApp

    @staticmethod
    def _app_import_error():
        return _APP_IMPORT_ERROR


    # ---------------------------------------------------------------- status


    # ------------------------------------------------------ search / library



    # Game edits write the library and re-stage launcher scripts (disk I/O,
    # safe writes in root mode): run them off Decky's event loop.









    # ------------------------------------------------------------- downloads

    # qBittorrent managed by GameDeck (no root, controller only)

    # aria2c managed by GameDeck (optional HTTP accelerator, root-free)

    # ------------------------------------------------------------- settings

    # --------------------------------------------------------------- sources

    # --------------------------------------------------- Steam catalog mode
    # ------------------------------------------------------- plugin self-update












def _guard_backend_rpcs(cls):
    """While the backend is starting (or failed to start) ``self.app`` is None.

    Every RPC that needs it used to die with ``AttributeError: 'NoneType' object has no
    attribute …`` — shown as-is in the UI. They now fail with one clear message that
    includes the bootstrap stage. RPCs that work without the backend (status,
    diagnostic, plugin updates/rollback, Decky reload) or that already handle a missing
    backend are left untouched; return types are unchanged for a running backend.

    An explicit skip list is preferred over ``inspect.getsource`` so a .pyc-only
    install still gets the same guard, and so poll RPCs that already return a
    stable empty payload are never wrapped into a RuntimeError.
    """
    import functools
    import inspect as _inspect
    skip = {
        'get_backend_diagnostic', 'get_status', 'export_controller_diagnostic',
        'get_plugin_update_status', 'configure_plugin_update', 'check_plugin_update',
        'install_plugin_update', 'get_plugin_update_progress', 'rollback_plugin_update',
        'reload_decky_loader',
        'get_logs', 'get_runners', 'get_controller_state', 'pairing_status',
        'clear_history', 'get_launch_status', 'get_provider_registry_status',
        'catalog_sync_job_status', 'get_catalog_jobs',
        'get_catalog', 'get_catalog_light', 'get_catalog_light_since', 'get_catalog_overview', 'get_catalog_light_page',
        'reconcile_runtime_state', 'recover_after_resume',
        'catalog_auto_match_status', 'cancel_catalog_auto_match', 'steamgriddb_status',
        'first_run', 'diagnose', 'run_target_smoke',
        'get_dependency_status', 'get_dependency_jobs',
        'qbit_manager_status', 'qbit_manager_install',
    }
    # RPC methods may live on domain mixins. Walk the MRO and install guarded
    # wrappers on the concrete Decky Plugin class so inherited RPCs get exactly the
    # same backend-unavailable behaviour as methods defined directly in main.py.
    methods = {}
    for owner in reversed(cls.__mro__[:-1]):
        for name, fn in vars(owner).items():
            if _inspect.iscoroutinefunction(fn):
                methods[name] = fn
    strict_missing_backend = {'get_library', 'get_settings'}   # An empty answer would be taken for a library, or settings, that are empty
    for name, fn in list(methods.items()):
        if name.startswith('_') or name in skip:
            continue
        try:
            src = _inspect.getsource(fn)
        except (OSError, TypeError):
            src = ''
        names = getattr(getattr(fn, '__code__', None), 'co_names', ())
        needs_app = (
            'self.app' in src or 'self._sync_' in src or '_update_game' in src
            or 'app' in names or any(n.startswith('_sync_') for n in names) or '_update_game' in names
        )
        if not needs_app:
            continue
        if name not in strict_missing_backend and src and ('self.app is None' in src or 'if not self.app' in src):
            continue

        def make(f):
            @functools.wraps(f)
            async def wrapper(self, *args, **kwargs):
                if getattr(self, 'app', None) is None:
                    stage = str((getattr(self, '_bootstrap', {}) or {}).get('stage') or 'démarrage')
                    raise RuntimeError(f'Backend GameDeck indisponible ({stage}) : réessayer dans quelques secondes ou voir le diagnostic')
                return await f(self, *args, **kwargs)
            return wrapper
        setattr(cls, name, make(fn))
    return cls


_guard_backend_rpcs(Plugin)
if _PACKAGE_IMPORT_ERROR:
    from gamedeck_update import recovery_plugin
    Plugin = recovery_plugin(decky, ROOT, BACKEND_VERSION, *_PACKAGE_IMPORT_ERROR)
