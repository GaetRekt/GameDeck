"""Private launcher spaces that no association uses any more: list them, delete one on explicit request.

A space holds a launcher's own prefix, settings and, for Plutonium, the signed-in session. It is
never deleted as a side effect: removing an association or a game keeps it. Only a space GameDeck
created (receipt in place), that no association references, can be deleted here.
"""
import json
import os
import re
import shutil
import stat
from pathlib import Path

from .managed_runtime_tree import tool_lease
from .i18n import tr

PAIR = re.compile(r'community-[0-9a-f]{24}')
CB_ROOT, PLUTONIUM_ROOT, STANDALONE_ROOT = 'community-cb-associations', 'community-plutonium', 'community-standalone'
PLUTONIUM_ID = 'plutonium-shared'


def _real_dir(path):
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except OSError:
        return False


def _receipt(root):
    try:
        fd = os.open(root / 'receipt.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as stream:
            data = json.loads(stream.read(4097))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _size(root, budget=300000):
    total = seen = 0
    for base, dirs, files in os.walk(root, followlinks=False):
        for name in files + dirs:
            seen += 1
            if seen > budget:
                return None  # Too large to measure quickly: the size is simply not shown.
            try:
                total += os.lstat(os.path.join(base, name)).st_size
            except OSError:
                pass
    return total


def _candidates(service):
    """(id, launcher name, path, lease kind) of every recognised space without an association."""
    state = service.store.load()
    rows = [row for row in state.values() if isinstance(row, dict)] if isinstance(state, dict) else []
    used = set(state) if isinstance(state, dict) else set()
    tools = Path(service.app.dependencies.tools)
    found = []
    root = tools / CB_ROOT
    if _real_dir(root):
        for name in sorted(os.listdir(root))[:64]:
            receipt = _receipt(root / name) if PAIR.fullmatch(name) and name not in used and _real_dir(root / name) else {}
            if receipt.get('kind') == 'gamedeck-cb-workspace' and receipt.get('pair_id') == name:
                found.append((name, 'CB Launcher', root / name, 'cb-workspace-' + name))
    root = tools / STANDALONE_ROOT   # a standalone client's space: one per association, like CB's
    if _real_dir(root):
        from .community_standalone_recipes import STANDALONE_PROFILES, content
        for name in sorted(os.listdir(root))[:64]:
            receipt = _receipt(root / name) if PAIR.fullmatch(name) and name not in used and _real_dir(root / name) else {}
            try:
                launcher = content(receipt.get('content'))['launcher'] if receipt.get('kind') == 'gamedeck-standalone-workspace' and receipt.get('pair_id') == name else ''
            except ValueError:
                launcher = ''
            if launcher:
                found.append((name, next(p['name'] for p in STANDALONE_PROFILES if p['id'] == launcher), root / name, 'standalone-' + name))
    shared = tools / PLUTONIUM_ROOT
    if not any(row.get('launcher_id') == 'plutonium' for row in rows) and _real_dir(shared) and _receipt(shared).get('kind') == 'gamedeck-plutonium-workspace':
        found.append((PLUTONIUM_ID, 'Plutonium', shared, 'plutonium-workspace'))
    return found


def _odamex_release(service, path):
    """For the last Odamex space: what GameDeck installed with it (the Flatpak and the runtimes it added), after the
    space itself is gone. Nothing for any other space."""
    content = str(_receipt(path).get('content', '')) if _receipt(path).get('kind') == 'gamedeck-standalone-workspace' else ''
    if content.startswith('oldunreal:'):   # the game's settings folder, when GameDeck's install made it (read before the space goes)
        from .community_standalone_oldunreal import homes, release as settings
        before = homes(path)
        return lambda: settings(service.app.dependencies, before)
    if content.startswith('toontown:'):   # The launcher and the runtimes GameDeck's install added
        from .community_standalone_toontown import noted, release as flatpak
        before = noted(path)
        return lambda: flatpak(service.app.dependencies, before)
    if not content.startswith('odamex:'):
        return lambda: None
    root = path.parent
    others = [name for name in os.listdir(root) if name != path.name and PAIR.fullmatch(name) and str(_receipt(root / name).get('content', '')).startswith('odamex:')]
    from .community_standalone_odamex import release
    return lambda: release(service.app.dependencies, path, others)


def spaces(service):
    return {'ok': True, 'items': [{'id': sid, 'launcher': name, 'bytes': _size(path), 'account': sid == PLUTONIUM_ID}
                                  for sid, name, path, _ in _candidates(service)]}


def delete(service, space_id):
    if not isinstance(space_id, str) or not (space_id == PLUTONIUM_ID or PAIR.fullmatch(space_id)):
        raise ValueError(tr('Espace privé invalide', 'Invalid private space'))
    with service.lock:
        match = next((row for row in _candidates(service) if row[0] == space_id), None)
        if match is None:
            raise ValueError(tr('Espace privé introuvable ou encore utilisé par une association', 'Private space not found or still used by an association'))
        _, _, path, lease = match
        try:
            with tool_lease(service.app.dependencies, lease):
                if not _real_dir(path):
                    raise ValueError(tr('Espace privé introuvable', 'Private space not found'))
                release = _odamex_release(service, path)
                shutil.rmtree(path)
                release()
        except RuntimeError:
            raise ValueError(tr('Espace privé occupé par une préparation en cours ; réessayer dans un instant', 'Private space busy with a preparation under way; try again in a moment')) from None
        except OSError:
            raise ValueError(tr('Suppression incomplète : vérifier qu’aucun jeu de ce launcher ne tourne, puis réessayer', 'Incomplete removal: check that no game of this launcher is running, then try again')) from None
    return {'ok': True, 'id': space_id}
