"""Photon editions played two on one console through SplitDeck's local server.

A game whose multiplayer goes through Photon (Exit Games' cloud) used to need that cloud: two copies on the same console
could not meet without it. SplitDeck 0.3.208 ships a local Photon server (Luxon) its handlers point the game at. Easy Red 2
is the first game qualified with it; Luxon announces Phasmophobia, R.E.P.O. and PEAK.

GameDeck only says so, for an installed edition that is a Photon one — its Online-Fix profile marked ``photon`` (Photon
Launcher, PhotonBridge), or a Unity build carrying ``Photon3Unity3D.dll`` / ``PhotonUnityNetworking.dll`` in its
``*_Data/Managed`` folder — and only while SplitDeck 0.3.208 or later is installed in Decky's plugins folder. Nothing is
written, nothing is started; an absent or older SplitDeck, or anything unreadable, and the page says what it said before.

Luxon covers PUN and Photon Realtime only. An edition carrying Photon
Fusion, Bolt or Quantum (they often ship ``Photon3Unity3D.dll`` too) is not said to be playable; a Unity IL2CPP build has
no ``*_Data/Managed`` and is read in its ``il2cpp_data/Metadata/global-metadata.dat`` (160 MB at most, read only) for the
same names, as SplitDeck does; PEAK and Phasmophobia, known to fail (Steam's web ticket, Unity Services), never are. The
words say « peut se jouer » rather than « jouable ».
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

MIN_VERSION = (0, 3, 208)
MAX_JSON = 64 * 1024
MAX_PLUGINS = 200
ASSEMBLIES = frozenset({'photon3unity3d.dll', 'photonunitynetworking.dll'})
NOT_COVERED = frozenset({'fusion.runtime.dll', 'fusion.realtime.dll', 'bolt.dll', 'photon.bolt.dll', 'quantum.engine.dll',
                         'quantum.core.dll', 'photon.deterministic.dll'})
META_PHOTON = (b'PhotonRealtime', b'Photon.Realtime', b'ExitGames.Client.Photon')
META_NOT_COVERED = (b'Fusion.Runtime', b'Photon.Bolt', b'Quantum.Core', b'Photon.Deterministic')   # Quantum: Songs of Silence
MAX_METADATA = 160 * 1024 * 1024
KNOWN_FAILURES = frozenset({3527290, 739630})       # PEAK (Steam's web ticket first), Phasmophobia (Unity Services 401)
KNOWN_FAILURE_TITLES = ('peak', 'phasmophobia')
_version_cache: dict = {'key': None, 'version': None, 'files': ()}
_photon_cache: dict = {}


def _home() -> Path:
    try:
        from .user_context import active
        ctx = active()
        home = getattr(ctx, 'home', None) if ctx is not None else None
        if home:
            return Path(str(home))
    except Exception:
        pass
    return Path(os.environ.get('DECKY_USER_HOME') or Path.home())


def plugins_dir() -> Path:
    own = os.environ.get('DECKY_PLUGIN_DIR')
    return Path(own).parent if own else _home() / 'homebrew' / 'plugins'


def _json(path: Path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_JSON:
            return {}
        doc = json.loads(path.read_text(encoding='utf-8', errors='replace'))
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def _mtime(path: Path):
    """When and how big: a file rewritten within the same tick of a coarse clock still differs by its size when its version appears."""
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def parse_version(text) -> tuple | None:
    """``'0.3.208'`` (a ``v`` in front, a ``-`` behind are allowed) → ``(0, 3, 208)``; None for anything else."""
    m = re.fullmatch(r'v?(\d{1,5})\.(\d{1,5})\.(\d{1,6})(?:[-+.][0-9A-Za-z.+-]{0,40})?', str(text or '').strip())
    return tuple(int(x) for x in m.groups()) if m else None


def splitdeck_version(folder: Path | None = None) -> tuple | None:
    """The version of the SplitDeck installed in Decky's plugins folder (read in its ``plugin.json``, else its
    ``package.json``), or None. Kept while the folder does not change."""
    root = Path(folder) if folder is not None else plugins_dir()
    try:
        key = (str(root), root.stat().st_mtime_ns, frozenset(os.listdir(root)))   # a folder added within the same tick
    except OSError:
        return None
    if _version_cache['key'] == key and all(_mtime(f) == t for f, t in _version_cache['files']):
        return _version_cache['version']   # an update written inside SplitDeck's own folder changes its plugin.json
    found, files = None, []
    try:
        entries = sorted(os.scandir(root), key=lambda e: e.name)[:MAX_PLUGINS]
    except OSError:
        entries = []
    for entry in entries:
        try:
            if entry.is_symlink() or not entry.is_dir(follow_symlinks=False):
                continue
        except OSError:
            continue
        meta = _json(Path(entry.path) / 'plugin.json')
        if str(meta.get('name') or '').strip().casefold() != 'splitdeck':
            continue
        files.append((Path(entry.path) / 'plugin.json', _mtime(Path(entry.path) / 'plugin.json')))
        version = parse_version(meta.get('version')) or parse_version(_json(Path(entry.path) / 'package.json').get('version'))
        if version and (found is None or version > found):
            found = version
    _version_cache.update(key=key, version=found, files=tuple(files))
    return found


def _metadata(path: Path) -> str:
    """'photon', 'other' (Fusion, Bolt) or '' from an IL2CPP build's global-metadata.dat, read in 4 MiB steps."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_METADATA:
            return ''
        found = set()
        tail = b''
        names = META_PHOTON + META_NOT_COVERED
        keep = max(len(n) for n in names) - 1
        with path.open('rb') as f:
            while True:
                chunk = f.read(4 * 1024 * 1024)
                if not chunk:
                    break
                block = tail + chunk
                found.update(n for n in names if n in block)
                tail = block[-keep:]
    except OSError:
        return ''
    if found & set(META_NOT_COVERED):
        return 'other'
    return 'photon' if found & set(META_PHOTON) else ''


def _library(install_dir) -> str:
    """'photon' for a Unity build with Photon's PUN or Realtime client, 'other' when it carries Fusion, Bolt or Quantum
    (not covered by Luxon), '' otherwise: ``<Game>_Data/Managed/`` at the top of the game or one folder down, else an
    IL2CPP build's metadata."""
    if not install_dir:
        return ''
    root = Path(str(install_dir))
    try:
        key = (str(root), root.stat().st_mtime_ns)
    except OSError:
        return ''
    if key in _photon_cache:
        return _photon_cache[key]
    found = ''
    for pattern in ('*_Data/Managed/*.dll', '*/*_Data/Managed/*.dll'):
        try:
            names = {p.name.casefold() for p in root.glob(pattern) if not p.is_symlink()}
        except OSError:
            continue
        if names & NOT_COVERED:
            found = 'other'
            break
        if names & ASSEMBLIES:
            found = 'photon'
            break
    if not found:
        for pattern in ('*_Data/il2cpp_data/Metadata/global-metadata.dat', '*/*_Data/il2cpp_data/Metadata/global-metadata.dat'):
            try:
                metas = [p for p in root.glob(pattern)][:2]
            except OSError:
                continue
            for meta in metas:
                found = _metadata(meta)
                if found:
                    break
            if found:
                break
    if len(_photon_cache) >= 512:
        _photon_cache.clear()
    _photon_cache[key] = found
    return found


def known_failure(game) -> bool:
    """A Photon game known to fail with the local server (PEAK, Phasmophobia)."""
    try:
        if int(game.get('steam_appid') or game.get('appid') or 0) in KNOWN_FAILURES:
            return True
    except (TypeError, ValueError):
        pass
    title = re.sub(r'[^a-z0-9]+', ' ', str(game.get('title') or game.get('name') or '').casefold()).strip()
    return title in KNOWN_FAILURE_TITLES


def photon_edition(game) -> bool:
    """True for an installed edition whose multiplayer goes through Photon."""
    if not isinstance(game, dict):
        return False
    if known_failure(game):
        return False
    library = _library(game.get('install_dir'))
    if library == 'other':
        return False                       # Fusion, Bolt or Quantum: not covered by Luxon, even with Online-Fix's profile
    profile = game.get('onlinefix_profile') if isinstance(game.get('onlinefix_profile'), dict) else {}
    if 'photon' in str(profile.get('variant') or '').split('+'):
        return True
    return library == 'photon'


def qualified(game, folder: Path | None = None) -> bool:
    """True when this installed edition is a Photon one and SplitDeck 0.3.208 or later is installed."""
    if not photon_edition(game):
        return False
    version = splitdeck_version(folder)
    return bool(version and version >= MIN_VERSION)


__all__ = ['ASSEMBLIES', 'KNOWN_FAILURES', 'MIN_VERSION', 'NOT_COVERED', 'known_failure', 'parse_version', 'photon_edition', 'plugins_dir', 'qualified', 'splitdeck_version']
