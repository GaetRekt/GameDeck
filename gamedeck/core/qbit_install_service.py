"""Managed qBittorrent profile and service/process startup."""
import os
import random
import subprocess
import time
from pathlib import Path
from ..downloaders.qbittorrent import QBittorrentClient
from .qbit_shared import SERVICE, pbkdf2_conf_value
from .i18n import tr


def _french():
    try:
        from .i18n import language
        return language() == 'fr'
    except Exception:
        return True


class QbitInstallServiceMixin:
    def _write_profile(self, port, username, password):
        self._ensure_dir(self.base, 0o700)
        self._ensure_dir(self.profile, 0o700)
        self._ensure_dir(self.conf.parent, 0o700)
        self._ensure_dir(self.staging_root)
        bt_port = random.SystemRandom().randint(20000, 60000)
        # No UPnP / NAT-PMP — GameDeck's qBittorrent never opens a port on the box; its language follows Steam's
        text = f"""[LegalNotice]
Accepted=true

[BitTorrent]
Session\\DefaultSavePath={self.staging_root}
Session\\Port={bt_port}
Session\\QueueingSystemEnabled=true

[Preferences]
General\\Locale={'fr' if _french() else 'en'}
Connection\\UPnP=false
Network\\PortForwardingEnabled=false
WebUI\\Enabled=true
WebUI\\Address=127.0.0.1
WebUI\\Port={port}
WebUI\\Username={username}
WebUI\\Password_PBKDF2={pbkdf2_conf_value(password)}
WebUI\\LocalHostAuth=true
WebUI\\CSRFProtection=true
WebUI\\ClickjackingProtection=true
WebUI\\HostHeaderValidation=true
WebUI\\UseUPnP=false
"""
        self._write_text(self.conf, text, 0o600)

    def _exec_args(self, binary, version):
        args = [str(binary), f'--profile={self.profile}']
        if self._major(version) >= 5:
            args.append('--confirm-legal-notice')
        return args

    def _write_unit(self, binary, version):
        self._ensure_dir(self.unit.parent, 0o700)
        cmd = ' '.join(f'"{a}"' if ' ' in a else a for a in self._exec_args(binary, version))
        text = f"""[Unit]
Description=qBittorrent (géré par GameDeck)

[Service]
Type=simple
ExecStart={cmd}
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=true

[Install]
WantedBy=default.target
"""
        self._write_text(self.unit, text, 0o644)

    def _spawn(self, binary, version):
        """Fallback when no systemd user instance is reachable."""
        self._ensure_dir(self.base, 0o700)
        logf = self.user.open_binary(self.base / 'qbittorrent.log', append=True, mode=0o600) if self.user else open(self.base / 'qbittorrent.log', 'ab')
        try:
            kwargs=dict(stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT, start_new_session=True, close_fds=True, umask=0o077)
            if self.user:
                p = self.user.popen(self._exec_args(binary, version), **kwargs)
            else:
                p = subprocess.Popen(self._exec_args(binary, version), env=self._user_env(), **kwargs)
        finally:
            logf.close()
        self._write_text(self.pidfile, str(p.pid), 0o600)
        return p.pid

    def _pid_is_ours(self, pid):
        """Validate the PID identity immediately before signalling it.

        A stale PID file is not enough: the kernel may reuse a PID after qBittorrent
        exits.  The profile argument is unique to GameDeck's private instance and is
        therefore rechecked before every destructive signal.
        """
        try:
            pid = int(pid)
            if pid <= 1:
                return False
            cmdline = Path(f'/proc/{pid}/cmdline').read_bytes()
            return str(self.profile).encode() in cmdline
        except (OSError, ValueError, TypeError):
            return False

    def _pid_alive(self):
        try:
            if self.user:raw=self.user.read_text(self.pidfile,max_bytes=128)
            else:
                from .user_io import safe_read_text
                raw=safe_read_text(self.pidfile,max_bytes=128)
            pid = int(raw.strip())
            return pid if self._pid_is_ours(pid) else None
        except (OSError, ValueError):
            return None

    def _log_tail(self, limit=1400):
        try:
            p=self.base/'qbittorrent.log';n=max(256,int(limit or 1400))
            if self.user:fh=self.user.open_read_binary(p,max_bytes=64*1024*1024)
            else:
                from .user_io import safe_open_read_binary
                fh=safe_open_read_binary(p,max_bytes=64*1024*1024)
            with fh:
                try:fh.seek(-n,os.SEEK_END)
                except OSError:fh.seek(0)
                data=fh.read(n)
            return data.decode('utf-8',errors='replace').strip().replace('\x00','')
        except (OSError,PermissionError,ValueError):
            return ''

    def _wait_ready(self, url, username, password, timeout=40):
        deadline = time.time() + timeout
        last = ''
        while time.time() < deadline:
            try:
                c = QBittorrentClient(url, username, password, timeout=5)
                c.login()
                return c.webapi_version()
            except Exception as e:
                last = str(e)
                time.sleep(1)
        raise RuntimeError(tr(f'qBittorrent ne répond pas après {timeout} s ({last})', f'qBittorrent does not answer after {timeout} s ({last})'))

    def _start_service(self, binary, version):
        if self._systemd_ok():
            self._write_unit(binary, version)
            failure = ''
            for args in (('daemon-reload',), ('enable', '--now', SERVICE), ('restart', SERVICE)):
                r = self._systemctl(*args)
                if not r or r.returncode != 0:
                    failure = f"systemctl --user {' '.join(args)} : {(r.stderr if r else '') or 'échec'}"
                    break
            if not failure:
                return 'systemd'
            # A Decky session can expose the user systemd bus while refusing a unit
            # start. Keep the controller-only promise: clean the partial unit and fall
            # back to a private user process instead of failing the whole installation.
            self._log('warning', failure + ' · repli en processus utilisateur')
            self._systemctl('stop', SERVICE, timeout=10)
            self._systemctl('disable', SERVICE, timeout=10)
            try:
                self.unit.unlink()
            except OSError:
                pass
            self._systemctl('daemon-reload', timeout=10)
        if not self._pid_alive():
            self._spawn(binary, version)
        return 'process'

