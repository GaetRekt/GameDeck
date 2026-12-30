import os
import subprocess
from pathlib import Path

from .runners import find_executable
from .target_smoke_checks import run_target_checks
from .redaction import redact_text


class TargetSmoke:
    """Read-only on-device smoke tests for a Decky/Steam Gaming Mode target."""
    def __init__(self, app):
        self.app = app
        self.home = Path(app.home)

    def _uid(self):
        try:
            return self.home.stat().st_uid
        except OSError:
            return os.getuid()

    def _run(self, args, timeout=6):
        try:
            p = (self.app.user.run(list(args), capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
                 if getattr(self.app, 'user', None) else subprocess.run(list(args), capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL))
            out = (p.stdout or p.stderr or '').strip()
            return p.returncode == 0, out[:4000], p.returncode
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, redact_text(e), None

    def _find_executable(self, name):
        # Keep lookup in the public facade so historical tests/integrations that
        # monkeypatch gamedeck.core.target_smoke.find_executable still work.
        return find_executable(name, self.home)

    @staticmethod
    def _processes(uid=None):
        rows = []
        try:
            procs = list(Path('/proc').iterdir())
        except OSError:
            return rows
        for proc in procs:
            if not proc.name.isdigit():
                continue
            try:
                if uid is not None and proc.stat().st_uid != uid:
                    continue
                comm = (proc / 'comm').read_text(errors='ignore').strip()
                cmd = (proc / 'cmdline').read_bytes().replace(b'\0', b' ').decode(errors='ignore').strip()
                rows.append((int(proc.name), comm, cmd))
            except (OSError, ValueError):
                continue
        return rows

    @staticmethod
    def _has_process(rows, *needles):
        ns = tuple(str(x).lower() for x in needles)
        for pid, comm, cmd in rows:
            hay = f'{comm} {cmd}'.lower()
            if any(n in hay for n in ns):
                return pid, comm, cmd
        return None

    @staticmethod
    def _check(cid, label, ok, detail='', severity='fail', **extra):
        return {'id': cid, 'label': label, 'ok': bool(ok), 'severity': 'pass' if ok else severity, 'detail': str(detail or ''), **extra}

    def run_sync(self):
        return run_target_checks(self)

    @staticmethod
    def summarize(checks):
        passed = sum(1 for x in checks if x.get('ok'))
        warnings = sum(1 for x in checks if not x.get('ok') and x.get('severity') == 'warn')
        failed = sum(1 for x in checks if not x.get('ok') and x.get('severity') != 'warn')
        return {'total': len(checks), 'passed': passed, 'warnings': warnings, 'failed': failed, 'ok': failed == 0}
