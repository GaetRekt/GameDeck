"""Where large catalogue downloads/spools live, and conditional-request headers."""
from __future__ import annotations

import os
from pathlib import Path

_DOWNLOAD_DIR = None


def configure_download_dir(path):
    """Keep catalogue downloads on disk.

    /tmp is a tmpfs (RAM) on SteamOS and CachyOS: a 450 MiB catalogue spooled there cost
    450 MiB of RAM on top of its parse.  GameDeck points this at its runtime directory.
    """
    global _DOWNLOAD_DIR
    try:
        p = Path(path)
        p.mkdir(parents=True, exist_ok=True, mode=0o700)
        _DOWNLOAD_DIR = str(p) if os.access(p, os.W_OK | os.X_OK) else None
    except OSError:
        _DOWNLOAD_DIR = None
    if _DOWNLOAD_DIR:
        _remove_stale(Path(_DOWNLOAD_DIR))
    return _DOWNLOAD_DIR


# Partial downloads / spools left by a crashed or older backend (never a fresh one: a
# reload overlap may still be using it).
_STALE_PREFIXES = ('.gamedeck-catalog-', '.gamedeck-gsh-spool-')
_STALE_AGE_S = 6 * 3600


def _remove_stale(directory):
    import time
    now = time.time()
    try:
        entries = list(directory.iterdir())
    except OSError:
        return
    for entry in entries:
        if not entry.name.startswith(_STALE_PREFIXES):
            continue
        try:
            if now - entry.lstat().st_mtime > _STALE_AGE_S:
                entry.unlink()
        except OSError:
            pass


def folder_of(directory, pid):return Path(directory) / f'sync-{pid}'   # One synchronisation's downloads: over a gigabyte nobody else reads, gone with it


def remove_left_folders(directory):
    """The folders of synchronisations that ended without removing theirs."""
    import shutil
    for entry in list(Path(directory).glob('sync-*')):
        pid = entry.name[5:]
        if pid.isdigit() and not Path('/proc', pid).exists():shutil.rmtree(entry, ignore_errors=True)


def download_dir():
    """Configured directory, or ``None`` (system temporary directory)."""
    return _DOWNLOAD_DIR


def conditional_headers(headers, validators):
    """Request headers making a catalogue refresh conditional on a previous answer."""
    out = dict(headers or {})
    validators = validators if isinstance(validators, dict) else {}
    if validators.get('etag'):
        out['If-None-Match'] = str(validators['etag'])
    if validators.get('last_modified'):
        out['If-Modified-Since'] = str(validators['last_modified'])
    return out


__all__ = ['conditional_headers', 'configure_download_dir', 'download_dir', 'folder_of', 'remove_left_folders']
