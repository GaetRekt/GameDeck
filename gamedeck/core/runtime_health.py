"""Tiny persistent lifecycle marker for post-crash diagnostics.

A hard Decky/plugin process death cannot write a traceback to GameDeck's own log.  This
marker records that a backend generation was running and lets the *next* generation tell
whether the previous one stopped cleanly, entered Decky's unload path, or disappeared
without a stop request on the same OS boot.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

from .store import JsonStore
from .atomic_sweep import sweep_stale_temps  # noqa: F401  (re-exported for app start-up)


def _boot_id() -> str:
    try:
        return Path('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip()[:80]
    except OSError:
        return ''


class RuntimeHealth:
    def __init__(self, settings_dir, version: str):
        self.store = JsonStore(Path(settings_dir) / 'runtime-health.json', {})
        self.version = str(version or '')
        self.pid = int(os.getpid())
        self.boot_id = _boot_id()
        self._current = {}

    def start(self):
        now = int(time.time())
        previous = self.store.load() or {}
        if not isinstance(previous, dict):
            previous = {}
        prev_state = str(previous.get('state') or '')
        prev_boot = str(previous.get('boot_id') or '')
        same_boot = bool(self.boot_id and prev_boot and self.boot_id == prev_boot)
        prev_version = str(previous.get('version') or '')
        if prev_state == 'running' and same_boot and prev_version and prev_version != self.version:
            shutdown = 'version-upgrade'
        elif prev_state == 'running' and same_boot:
            shutdown = 'unclean'
        elif prev_state == 'stop-requested':
            shutdown = 'requested-unload'
        elif prev_state == 'stopped':
            shutdown = 'clean'
        elif prev_state == 'running' and self.boot_id and prev_boot and not same_boot:
            shutdown = 'system-reboot'
        elif prev_state:
            shutdown = 'unknown'
        else:
            shutdown = 'first-start'
        current = {
            'state': 'running', 'version': self.version, 'pid': self.pid,
            'boot_id': self.boot_id, 'started_at': now,
            'previous_shutdown': shutdown,
            'unclean_restart': shutdown == 'unclean',
            'previous_state': prev_state,
            'previous_version': prev_version,
            'previous_pid': int(previous.get('pid') or 0),
            'previous_started_at': int(previous.get('started_at') or 0),
            'previous_stop_requested_at': int(previous.get('stop_requested_at') or 0),
        }
        self.store.save(current)
        self._current = current
        return dict(current)

    def stop_requested(self, reason='decky-unload'):
        now = int(time.time())
        current = self.snapshot()
        current.update({'state': 'stop-requested', 'stop_requested_at': now, 'stop_reason': str(reason or 'decky-unload')[:80]})
        self.store.save(current); self._current = current
        return dict(current)

    def stopped(self):
        now = int(time.time())
        current = self.snapshot()
        current.update({'state': 'stopped', 'stopped_at': now})
        self.store.save(current); self._current = current
        return dict(current)

    def snapshot(self):
        if self._current:
            return dict(self._current)
        try:
            row = self.store.load() or {}
            return dict(row) if isinstance(row, dict) else {}
        except Exception:
            return {}


def console_restarted(settings_dir) -> bool:
    """Whether the console itself started again since GameDeck's last run — its boot
    differs from the one GameDeck's last run wrote. Read while the stores recover, before `RuntimeHealth.start` rewrites
    the file. False when unknown."""
    try:
        row = JsonStore(Path(settings_dir) / 'runtime-health.json', {}).load() or {}
    except Exception:
        return False
    previous, now = str(row.get('boot_id') or '') if isinstance(row, dict) else '', _boot_id()
    return bool(previous and now and previous != now)


def interrupted_words(settings_dir) -> tuple[str, str]:
    """The cause of an interruption, French and English: the console turned off, or GameDeck started again."""
    if console_restarted(settings_dir):
        return 'Arrêté quand la console s’est éteinte', 'Stopped when the console was turned off'
    return 'Arrêté au redémarrage de GameDeck', 'Stopped when GameDeck restarted'
