"""Blocking/async installation backends for Installer.

This module owns source-specific orchestration (HTTP, GOG, Flatpak and itch).
Filesystem finalization and uninstall policy remain on the public Installer facade.
"""
import asyncio
import os
import re
import shutil
import subprocess
from pathlib import Path

from ..integrations.butlerd import ItchService
from .downloads import DownloadCancelled, DownloadInterrupted
from .safety import safe_id, safe_install_name
from .redaction import redact_text;from .i18n import tr
class _AlreadyInstalled(Exception):
    """Internal: the Flatpak exists before GameDeck touched it."""
class InstallerBackendMixin:
    # ------------------------------------------------------------------ install
    async def install(self, item):
        item = dict(item)
        item['id'] = safe_id(item.get('id') or 'game')
        try:
            chosen = await asyncio.to_thread(self._install_root, item.get('install_root') or None)
        except ValueError as e:
            return {'ok': False, 'error': redact_text(e)}
        # Per-install root carried by the item (no shared state between concurrent installs).
        item['_root'] = str(chosen)
        # <root>/<id> must never alias ~/Games/GameDeck (GameDeck's data tree).
        item['id'] = safe_install_name(chosen, item['id'], self.home)
        if not item.get('install_root'):
            self.root = chosen
        kind = item.get('kind')
        if kind == 'local':
            game = self._game(item, item['executable'])
            game, staged = await asyncio.to_thread(self._stage, game)
            return {'ok': True, 'game': game, 'steam': staged}
        if kind == 'generated-demo':
            return await asyncio.to_thread(self._install_generated_demo_sync, item)
        if kind == 'gogdl':
            return await self._install_gog(item)
        if kind == 'itch':
            return await self._install_itch(item)
        if kind == 'flatpak':
            return await self._install_flatpak(item)
        if kind != 'http':
            return {'ok': False, 'error': 'Unsupported artifact kind'}
        try:
            def started(did):
                self.downloads.patch(did, **{k:item[k] for k in ('catalog_id','catalog_provider','catalog_source_id','artwork','version','origin_source','update_mode','trial') if k in item})
            src = await self.downloads.http(item['url'], item.get('filename', 'game.bin'), item.get('checksum'), item.get('title'), on_started=started)
        except DownloadCancelled:
            return {'ok': False, 'cancelled': True, 'error': tr('Téléchargement annulé', 'Download cancelled')}
        except DownloadInterrupted:
            return {'ok': False, 'interrupted': True, 'error': tr('Téléchargement interrompu par le rechargement du Catalogue', 'Download interrupted by the reload of the Catalog')}
        except Exception as e:
            return {'ok': False, 'error': tr('Téléchargement : ', 'Download: ')+redact_text(e)}
        if item.get('update_mode'):
            try:
                return await asyncio.to_thread(self._apply_http_update_sync, item, src)
            except Exception as e:
                try:
                    await asyncio.to_thread(src.unlink, missing_ok=True)
                    if self.downloads and hasattr(self.downloads, 'release_artifact'):
                        await asyncio.to_thread(self.downloads.release_artifact, src)
                except OSError:
                    pass
                return {'ok':False,'error':tr('Mise à jour HTTP : ', 'HTTP update: ')+redact_text(e)}
        return await asyncio.to_thread(self._finalize_http_install_sync, item, src)
    def _drop_download_process(self,did):
        lock=getattr(self.downloads,'_process_lock',None)
        if lock:
            with lock:self.downloads.processes.pop(did,None)
        else:self.downloads.processes.pop(did,None)
    async def _install_gog(self, item):
        gogdl = Path(item.get('gogdl_path', ''))
        auth = Path(item.get('gog_auth_path', ''))
        if not await asyncio.to_thread(lambda: gogdl.is_file() and auth.is_file()):
            return {'ok': False, 'error': tr('gogdl/session Heroic GOG introuvable', 'gogdl/Heroic GOG session not found')}
        dest = Path(item.get('_root') or self.root) / item['id']
        platform = item.get('gog_platform', 'windows')
        cfg = str(item.get('gog_config_path') or self.home / '.config/heroic/gogdlConfig')
        support = Path(cfg) / 'heroic_gogdl' / 'gog-support' / safe_id(item.get('external_id'))
        def prepare_dirs():
            if self.user:
                self.user.ensure_dir(dest); self.user.ensure_dir(support)
            else:
                dest.mkdir(parents=True, exist_ok=True); support.mkdir(parents=True, exist_ok=True)
        # External libraries and runuser-backed mkdir/chown can block on mounts.
        await asyncio.to_thread(prepare_dirs)
        cmd = [str(gogdl), '--auth-config-path', str(auth), 'download', str(item.get('external_id')), '--platform', platform,
               '--path', str(dest), '--support', str(support)]
        selected = [str(x) for x in (item.get('dlcs') or []) if re.fullmatch(r'\d+', str(x))]
        cmd += ['--with-dlcs', '--dlcs', ','.join(selected)] if selected else ['--skip-dlcs']
        cmd += ['--lang', 'en-US']
        env = os.environ.copy()
        env['GOGDL_CONFIG_PATH'] = cfg
        did = await asyncio.to_thread(self.downloads.begin, 'gog', item.get('title', 'GOG'), dest)
        await asyncio.to_thread(self.downloads.patch, did, status='downloading', catalog_id=item.get('catalog_id'))
        tail = []
        try:
            if self.user:
                # Keep GOGDL_CONFIG_PATH. An earlier version spawned runuser with env=None, i.e.
                # the root backend environment, so gogdl silently used its default config
                # directory instead of Heroic's in root mode.
                env = self.user.env(env)
                cmd = self.user.command(cmd, env=env)
            proc = await asyncio.create_subprocess_exec(*cmd, env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
            lock=getattr(self.downloads,'_process_lock',None)
            if lock:
                with lock:self.downloads.processes[did]=proc
            else:self.downloads.processes[did]=proc
            last = -1
            while True:
                line = await proc.stdout.readline()
                if not line:
                    break
                tail = (tail + [line.decode(errors='replace').rstrip()])[-15:]
                m = re.search(rb'(\d+(?:\.\d+)?)%', line)
                if m:
                    pct = min(100, int(float(m.group(1))))
                    if pct != last:
                        last = pct
                        await asyncio.to_thread(self.downloads.patch, did, progress=pct)
            rc = await proc.wait()
            InstallerBackendMixin._drop_download_process(self,did)
            if rc:
                if self.downloads.shutdown_requested():
                    await asyncio.to_thread(self.downloads.patch,did,status='error',interrupted=True,error=tr('Interrompu par le rechargement du Catalogue', 'Interrupted by the reload of the Catalog'))
                    return {'ok':False,'interrupted':True,'error':tr('Téléchargement GOG interrompu par le rechargement du Catalogue', 'GOG download interrupted by the reload of the Catalog')}
                if (await asyncio.to_thread(self.downloads.get, did) or {}).get('status') == 'cancelled':
                    return {'ok': False, 'error': tr('Téléchargement GOG annulé', 'GOG download cancelled'), 'cancelled': True}
                await asyncio.to_thread(self.downloads.fail, did, f'gogdl exit {rc}')
                self._log('error', 'gogdl: ' + ' | '.join(tail))
                return {'ok': False, 'error': tr(f'gogdl a échoué (code {rc}). Détails dans le journal du Catalogue.', f'gogdl failed (code {rc}). See the Catalog log.')}
            await asyncio.to_thread(self.downloads.complete, did)
        except asyncio.CancelledError:
            InstallerBackendMixin._drop_download_process(self,did)
            try:
                if 'proc' in locals() and proc.returncode is None:
                    proc.terminate()
                    try:await asyncio.wait_for(proc.wait(),3)
                    except asyncio.TimeoutError:
                        proc.kill();await proc.wait()
            except (ProcessLookupError,OSError):
                pass
            await asyncio.to_thread(self.downloads.patch,did,status='cancelled')
            raise
        except Exception as e:
            InstallerBackendMixin._drop_download_process(self,did)
            await asyncio.to_thread(self.downloads.fail, did, e)
            return {'ok': False, 'error': 'gogdl: '+redact_text(e)}
        return await asyncio.to_thread(self._finish_gog_install_sync, item, dest)
    async def _install_flatpak(self, item):
        flatpak=shutil.which('flatpak')
        if not flatpak:return {'ok':False,'error':tr('Flatpak introuvable', 'Flatpak not found')}
        appid=str(item.get('flatpak_app_id') or item.get('id') or '')
        remote=str(item.get('flatpak_remote') or 'flathub')
        # Reverse-DNS only: an id starting with '-' was passed to flatpak as an option.
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*(\.[A-Za-z0-9_-]+){2,}',appid) or len(appid)>255:
            return {'ok':False,'error':tr('Application Flatpak non reconnue', 'Flatpak application not recognised')}
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}',remote):return {'ok':False,'error':tr('Remote Flatpak invalide', 'Invalid Flatpak remote')}
        def run(cmd,timeout=1800):
            r=(self.user.run(cmd,capture_output=True,text=True,timeout=timeout) if self.user else subprocess.run(cmd,capture_output=True,text=True,timeout=timeout))
            if r.returncode:raise RuntimeError((r.stderr or r.stdout or f'flatpak exit {r.returncode}')[-1200:].strip())
            return r
        # Already installed (user *or* system installation, e.g. SteamOS/Bazzite apps):
        # just wrap it. Never reinstall it per-user, and never uninstall it later.
        # Every Flatpak process is blocking I/O: keep it off Decky's asyncio loop,
        # including the fast-looking info/remotes probes (they can wait on Flatpak locks).
        try:
            info=await asyncio.to_thread(
                self.user.run if self.user else subprocess.run,
                [flatpak,'info',appid], capture_output=True, text=True, timeout=30
            )
            pre=info.returncode==0
        except Exception:
            pre=False
        try:
            if pre:raise _AlreadyInstalled()
            rem=(await asyncio.to_thread(run,[flatpak,'remotes','--user','--columns=name'],60)).stdout.split()
            if remote not in rem:
                if remote!='flathub':return {'ok':False,'error':tr(f'Remote Flatpak « {remote} » absent', f'Flatpak remote « {remote} » missing')}
                await asyncio.to_thread(run,[flatpak,'remote-add','--user','--if-not-exists','flathub','https://flathub.org/repo/flathub.flatpakrepo'],120)
            await asyncio.to_thread(run,[flatpak,'install','--user','--noninteractive','-y',remote,appid],3600)
        except _AlreadyInstalled:pass
        except Exception as e:return {'ok':False,'error':'Flatpak : '+redact_text(e)}
        return await asyncio.to_thread(self._finish_flatpak_install_sync, item, flatpak, appid, remote, pre)

    async def _install_itch(self, item):
        # Compatibility: tests/plugins have historically monkeypatched
        # gamedeck.core.installer.ItchService. Resolve through the public facade so
        # the modular split does not silently bypass that extension point.
        from . import installer as _installer_api
        service_cls = _installer_api.ItchService
        svc = (service_cls(self.home, self.settings_dir, item.get('butler_path', ''), self.user) if self.user else service_cls(self.home, self.settings_dir, item.get('butler_path', '')))
        svc.db_path = Path(item.get('butler_db') or svc.db_path)
        # Butler owns the actual game files. Point its install location at the
        # selected/default GameDeck library as well; an earlier version only moved the tiny wrapper.
        svc.install_root = Path(item.get('_root') or self.root) / 'GameDeck' / 'Itch'
        did = await asyncio.to_thread(self.downloads.begin, 'itch', item.get('title', 'itch.io'), svc.install_root)
        await asyncio.to_thread(self.downloads.patch, did, status='installing', catalog_id=item.get('catalog_id'))
        try:
            r = await asyncio.to_thread(svc.install, item['itch_game'], item['itch_upload'])
            await asyncio.to_thread(self.downloads.complete, did)
        except Exception as e:
            await asyncio.to_thread(self.downloads.fail, did, e)
            return {'ok': False, 'error': 'itch.io/butler: '+redact_text(e)}
        return await asyncio.to_thread(self._finish_itch_install_sync, item, svc, r)
