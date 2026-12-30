"""Tracked, isolated Windows installer execution (called from an install worker)."""
import os
import signal
import subprocess
import time
from pathlib import Path

from .installation_presence import external_path_available
from .redaction import redact_text
from .safety import safe_id;from .i18n import tr;from .install_scope import NO_UNIT, wrap


def stop_installer_session(proc):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if proc.poll() is not None:
            return
        try:
            os.killpg(proc.pid, sig)
        except ProcessLookupError:
            return
        proc.wait(timeout=3) if sig == signal.SIGKILL else _term_wait(proc)


def _term_wait(proc):
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


class LaunchInstallerMixin:
    def run_installer(self, game, args, *, register, cancelled, heartbeat, timeout=7200, verification=None, preparation=None, progress=None, idle_limit=None):
        """Wait for the real exit; keep privilege drop and the installer sandbox. The setup is stopped only when its
        process tree no longer works (installer_idle); ``timeout`` bounds it only while that tree cannot be measured."""
        exe = game.get('executable')
        proc = completion = None;unit = NO_UNIT
        try:
            if game.get('runner') not in {'wine', 'proton', 'umu'} or not Path(str(exe)).is_file():
                raise RuntimeError(tr('Installeur Windows introuvable', 'Windows installer not found'))
            for raw in (exe, game.get('install_dir'), game.get('prefix'), game.get('compat_tool')):
                if raw and not external_path_available(raw, self.home):
                    raise RuntimeError(tr('Stockage de l’installation indisponible', 'Installation storage unavailable'))
            if cancelled():return {'ok': False, 'cancelled': True}
            drop, uid, gid = self._drop_privileges()
            if os.geteuid() == 0 and uid == 0:
                raise RuntimeError(tr('Installation silencieuse refusée avec un utilisateur cible root', 'Silent installation refused with a root target user'))
            env = self._steam_env(uid)
            if drop:env['HOME'] = str(self.home);env.pop('SUDO_USER', None)
            env.setdefault('WINEDEBUG', '-all')
            env.setdefault('WINEDLLOVERRIDES', 'winemenubuilder.exe=d')
            from .installer_runtime_prepare import prepare
            runtime=prepare(self,cancelled,preparation)
            cmd = self._command(game, env, uid, gid) + list(args)
            cmd, sandboxed = self._sandbox_installer(cmd, {**game, 'sandbox_installer': True, 'installer_private_display': True}, env, uid, gid, runtime)
            if not sandboxed:
                raise RuntimeError(tr('Bubblewrap requis pour cette installation silencieuse', 'Bubblewrap is needed for this silent installation'))
            logdir = self.home / 'Games/GameDeck/Logs'
            self._mkdir(logdir, uid, gid)
            logfile = logdir / (safe_id(game.get('installer_job_id') or game['id']) + '.installer.log')
            kwargs = {}   # Its own systemd unit, never Decky's — a lack of memory stops the setup, not Decky
            cmd, scope = wrap(cmd, job=game.get('installer_job_id') or game.get('id') or '', **({'uid': uid, 'gid': gid} if drop else {}));unit = scope or NO_UNIT
            if drop and scope is None:   # systemd-run sets the user itself after making the unit
                try:
                    groups = os.getgrouplist(self.home.owner(), gid)
                except (KeyError, OSError):
                    groups = [gid]
                kwargs.update(user=uid, group=gid, extra_groups=groups)
            opener = self.user.open_binary(logfile, append=True, mode=0o600) if self.user else open(logfile, 'ab', buffering=0)
            with opener as out:
                self._own(logfile, uid, gid)
                log_start = out.seek(0, os.SEEK_END)
                log_stat = os.fstat(out.fileno())
                log_identity = (log_stat.st_dev, log_stat.st_ino)
                proc = subprocess.Popen(cmd, cwd=str(Path(exe).parent), env=env, stdin=subprocess.DEVNULL,
                                        stdout=out, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True, **kwargs)
            register(proc);unit.attach(proc.pid)
            from .inno_postinstall import completion_monitor
            try:completion = completion_monitor(game,proc,uid,cancelled,verification)
            except Exception as exc:self._log('warning','Finalisation vérifiée indisponible : '+redact_text(exc))
            from .installer_progress_log import bind_progress
            heartbeat=bind_progress(heartbeat,logfile,log_start,log_identity,uid,progress)
            started = time.monotonic()
            from .installer_activity import InstallerActivity;from .installer_idle import IDLE_LIMIT_S, IdleWatch
            idle = IdleWatch(InstallerActivity(proc.pid), limit=IDLE_LIMIT_S if idle_limit is None else idle_limit, blind_limit=timeout)
            while proc.poll() is None:
                elapsed = time.monotonic() - started
                if cancelled():
                    stop_installer_session(proc);unit.stop()
                    return {'ok': False, 'cancelled': True, 'exit_code': proc.returncode}
                if unit.tick(lambda: stop_installer_session(proc)):break   # the kernel killed one of its processes: the rest would wait on an error box
                if idle.expired():   # No processor time nor writes for the whole limit: it waits on something nobody sees
                    quiet = idle.quiet_for()
                    stop_installer_session(proc)
                    return {'ok': False, 'timed_out': True, 'idle_seconds': quiet, 'error': tr(f'L’installeur ne travaillait plus depuis {max(1, quiet // 60)} min', f'The setup had not worked for {max(1, quiet // 60)} min'), 'exit_code': proc.returncode}
                heartbeat(int(elapsed))
                if completion:
                    try:
                        was_signalled=completion.signalled;completion.tick()
                        if completion.signalled and not was_signalled:self._log('info','Inno : fichiers MD5 vérifiés ; fermeture du seul auxiliaire QuickSFV suivi')
                    except Exception as exc:
                        self._log('warning','Finalisation vérifiée désactivée : '+redact_text(exc));completion.close();completion=None
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    pass
            return unit.result({'ok': proc.returncode == 0, 'exit_code': proc.returncode, 'log': str(logfile), 'log_start': log_start, 'log_identity': log_identity,
                    **({} if proc.returncode == 0 else {'error': tr(f'Installeur terminé avec le code {proc.returncode}', f'Installer ended with code {proc.returncode}')})})
        except Exception as exc:
            return {'ok': False, 'error': redact_text(exc)}
        finally:
            if completion:completion.close()
            if proc is not None and proc.poll() is None:
                stop_installer_session(proc);unit.stop()
            unit.close()
