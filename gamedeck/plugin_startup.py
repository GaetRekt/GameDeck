"""Backend adoption/start lane for the Decky bootstrap lifecycle."""
import os; from .core.i18n import tr
import asyncio
import traceback
from .plugin_api.common import to_thread as _t
from .core.redaction import redact_text

class PluginStartupMixin:
    async def _start_app(self):
        try:
            if self._unloading:return
            self._bootstrap.update(stage='starting', error='', traceback='')
            await self.app.start()
            self._bootstrap.update(ready=True, stage='ready', error='', traceback='')
            if self.updater:
                try:
                    await _t(self.updater.mark_started)
                except Exception as exc:
                    self._update_log('warning', f'état de démarrage update non enregistré : {exc}')
                self._ensure_auto_update_task()
        except asyncio.CancelledError:
            self._bootstrap.update(ready=False, stage='cancelled', error=tr('Démarrage du Catalogue annulé', 'Catalog start cancelled'))
            raise
        except Exception as exc:
            err = redact_text(f"{type(exc).__name__}: {exc}")
            self._bootstrap.update(ready=False, stage='start-error', error=err, traceback=traceback.format_exc())
            self._auto_rollback(err)

    async def _adopt(self, app):
        if self._unloading:return
        self.app = app
        app._community_mutation_lock = getattr(self,'_game_mutation_lock',None)
        from .core.catalog_apart import Apart; app.catalog_sync_in_child = bool(os.environ.get('DECKY_PLUGIN_DIR')); Apart(app)   # under Decky the syncs, and whatever needs the whole of a large catalogue, run in a child (tests: in process)
        from .core.release_platform_memory import configure; held = getattr(getattr(getattr(app, 'library', None), 'store', None), 'path', None)
        configure(held.with_name('release-platforms.json') if held else None); from .core import identity_platforms; identity_platforms.configure(held.with_name('identity-platforms.json') if held else None)   # What each release's files are for; What each identity is on
        try:
            app.plugin_updater = self.updater
            if self.updater is not None:
                # Close the race between the initial idle check and the updater's
                # live-file transaction: the updater re-checks this immediately before
                # swapping main.py/gamedeck/dist.
                setter = getattr(self.updater, 'set_apply_guard', None)
                if callable(setter):
                    setter(self._auto_update_safe)
        except Exception:
            pass
        from .core.plugin_twins import report; report(app, getattr(self, '_twins_set_aside', None))
        try:  # Metadata found on a sheet is not written to the catalogue while pages are being turned
            from .plugin_api.browsing import idle_for
            app.catalog.deferred_metadata_idle = idle_for
        except Exception:
            pass
        # Transfer push channel (Decky ≥ 3 exposes decky.emit; older loaders keep polling).
        emit = getattr(self._decky_module(), 'emit', None)
        if callable(emit):
            app.event_emitter = emit
        try:  # A transfer that received nothing asks for the next way to download
            from .core.title_restore import start;start(app, held.parent if held else None);from .domains.install_next_method import arm;arm(app)   # The names an earlier version cut, given back once
        except Exception:
            pass
        # Local choice must work even while an external catalogue is loading.
        try:
            from .domains.launch_modes import start_launch_modes
            start_launch_modes(app)
        except Exception as exc:
            self._update_log('warning', 'Choix du mode indisponible : '+type(exc).__name__)
        load = asyncio.ensure_future(asyncio.to_thread(self.app.providers.load))
        try:
            await asyncio.wait_for(asyncio.shield(load), timeout=self.PROVIDER_LOAD_TIMEOUT)
        except asyncio.TimeoutError:
            self._bootstrap.update(
                ready=False, stage='providers-loading',
                error=tr(f'Chargement des sources > {self.PROVIDER_LOAD_TIMEOUT:g} s · poursuite en arrière-plan', f'Loading the sources > {self.PROVIDER_LOAD_TIMEOUT:g} s · going on in the background'),
                traceback='',
            )
            self._start_task = asyncio.create_task(self._finish_provider_load(load), name='gamedeck-provider-load')
            return
        except Exception as exc:
            err = redact_text(f"{type(exc).__name__}: {exc}")
            self._bootstrap.update(ready=False, stage='provider-error', error=err, traceback=traceback.format_exc())
            self._auto_rollback(err)
            return
        if self._unloading:return
        setattr(self.app, '_providers_preloaded', True)
        self._bootstrap.update(stage='constructed', error='', traceback='')
        self._start_task = asyncio.create_task(self._start_app(), name='gamedeck-start')

    async def _finish_provider_load(self, load):
        try:
            await asyncio.shield(load)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            err = redact_text(f"{type(exc).__name__}: {exc}")
            self._bootstrap.update(ready=False, stage='provider-error', error=err, traceback=traceback.format_exc())
            self._auto_rollback(err)
            return
        if self._unloading:return
        setattr(self.app, '_providers_preloaded', True)
        self._bootstrap.update(stage='constructed', error='', traceback='')
        await self._start_app()

    async def _adopt_late(self, construct):
        try:
            app = await construct
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self._bootstrap.update(
                ready=False, stage='construct-error', error=redact_text(f"{type(exc).__name__}: {exc}"),
                traceback=traceback.format_exc(),
            )
            self._auto_rollback(redact_text(f"{type(exc).__name__}: {exc}"))
            return
        if self._unloading:return
        self._bootstrap.update(error='')
        await self._adopt(app)
        task = self._start_task
        if task is not None and task is not asyncio.current_task():
            await task
