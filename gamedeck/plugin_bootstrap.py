"""Decky bootstrap lifecycle for GameDeck.

Kept separate from ``main.py`` so the plugin entry point remains small while preserving
Decky's historical ``Plugin._main`` / ``Plugin._unload`` lifecycle names.
"""
from __future__ import annotations

import asyncio
import os
import traceback
from .plugin_decky_context import PluginDeckyContextMixin
from .plugin_startup import PluginStartupMixin
from .plugin_sigterm import answer_sigterm, stop_once
from .core.runtime_metrics import observed_async
from .core.i18n import tr




class PluginBootstrapMixin(PluginDeckyContextMixin, PluginStartupMixin):
    async def _main(self):
        self._unloading = False
        try:
            from .core.decky_socket_compat import enable_eof_compat
            enable_eof_compat()
        except Exception:
            pass  # Compatibility failure must never block the plugin/updater bootstrap.
        try:
            answer_sigterm(self)
        except Exception:
            pass  # Decky's own handler stays
        try:  # Another copy named GameDeck in the plugins folder would be loaded in this one's place
            if os.environ.get('DECKY_PLUGIN_DIR') and os.environ.get('DECKY_PLUGIN_RUNTIME_DIR'):
                from .core.plugin_twins import set_aside
                self._twins_set_aside = set_aside(os.environ['DECKY_PLUGIN_DIR'], os.environ['DECKY_PLUGIN_RUNTIME_DIR'])
        except Exception:
            self._twins_set_aside = []
        # Construct the RPC backing object first (bounded), then return before the
        # heavier start/recovery phase. A pathological constructor is bounded so
        # Decky still receives a diagnostic instead of hanging forever.
        self._init_updater()
        App = self._get_app_class()
        if App is None:
            self._auto_rollback(self._app_import_error())
            return
        try:
            settings_dir = self._decky_path('DECKY_PLUGIN_SETTINGS_DIR')
            runtime_dir = self._decky_path('DECKY_PLUGIN_RUNTIME_DIR')
            home = self._decky_path('DECKY_USER_HOME')
            # Root Decky plugins get HOME=/root. User paths and '~' must resolve to
            # Decky's user home, not root's home.
            os.environ['HOME'] = str(home)
            self._bootstrap.update(stage='constructing', error='', traceback='')
            construct = asyncio.ensure_future(asyncio.to_thread(App, settings_dir, runtime_dir, home))
            try:
                app = await asyncio.wait_for(asyncio.shield(construct), timeout=self.CONSTRUCT_TIMEOUT)
            except asyncio.TimeoutError:
                self.app = None
                self._bootstrap.update(
                    ready=False,
                    stage='construct-timeout',
                    error=tr(f'Construction GameDeckApp bloquée plus de {self.CONSTRUCT_TIMEOUT:g} s · poursuite en arrière-plan',
                             f'GameDeckApp construction stuck for more than {self.CONSTRUCT_TIMEOUT:g} s · going on in the background'),
                    traceback='',
                )
                self._start_task = asyncio.create_task(self._adopt_late(construct), name='gamedeck-late-construct')
                return
            await self._adopt(app)
        except Exception as exc:
            self.app = None
            self._bootstrap.update(
                ready=False,
                stage='construct-error',
                error=f"{type(exc).__name__}: {exc}",
                traceback=traceback.format_exc(),
            )
            self._auto_rollback(f"{type(exc).__name__}: {exc}")

    @observed_async('lifecycle.unload')
    async def _unload(self):
        # Mark the generation dead before cancelling wrappers around to_thread(). The
        # underlying constructor/provider thread cannot be force-cancelled and may
        # complete later; startup code must never adopt it after Decky unloaded us.
        self._unloading = True
        self._bootstrap.update(ready=False, stage='unloading')
        for task in (self._auto_update_task, self._start_task, self._rollback_reload_task):
            if task and not task.done():
                task.cancel()
        # No await: when Decky's listener keeps the loop for itself, one would never come back (plugin_sigterm).
        # ``asyncio.to_thread`` cancellation does not stop an already-running updater worker: ``stop_once`` signals it
        # first, so a late download/verification cannot commit a file swap after unload.
        stop_once(self, 2.5)
