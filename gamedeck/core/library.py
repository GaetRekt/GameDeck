import uuid
from .store import JsonStore
from .installation_presence import installation_presence, _mount_table
from .i18n import tr


class Library:
    UPDATABLE = {'runner', 'prefix', 'compat_tool', 'compat_tool_before', 'steam_appid', 'executable', 'catalog_id', 'catalog_provider', 'catalog_source_id'}
    RUNNERS = {'native', 'wine', 'proton', 'umu'}

    def __init__(self, path, home=None):
        self.store = JsonStore(path, [], records=True)
        self.home = home

    def list(self):
        return self.store.load()

    def get(self, game_id):
        if not game_id:
            return None
        return next((x for x in self.list() if x.get('id') == game_id), None)

    def shown(self, game_id=None):
        """The rows as the interface is given them, each with the title it is shown under (`library_display`)."""
        from .library_display import with_display
        return [with_display(x) for x in self.list()] if game_id is None else with_display(self.get(game_id))

    def add_local(self, title, executable, runner='native', metadata=None):
        item = {'id': str(uuid.uuid4()), 'title': title, 'executable': executable, 'runner': runner, 'source': 'local'}
        if metadata:
            item.update(metadata)
        self.add(item)
        return {'ok': True, 'game': item}

    def add(self, item):
        item = dict(item)

        def fn(data):
            data[:] = [x for x in data if x.get('id') != item.get('id')]
            data.append(item)

        self.store.mutate(fn)
        return {'ok': True, 'game': item}

    def remove(self, game_id):
        def fn(data):
            data[:] = [x for x in data if x.get('id') != game_id]

        self.store.mutate(fn)
        return {'ok': True}

    def merge(self, game_id, patch):
        box = {}

        def fn(data):
            for row in data:
                if row.get('id') == game_id:
                    row.update(patch)
                    box['game'] = dict(row)

        self.store.mutate(fn)
        if 'game' not in box:
            return {'ok': False, 'error': 'Not found'}
        return {'ok': True, 'game': box['game']}

    def update(self, game_id, patch):
        safe = {k: v for k, v in (patch or {}).items() if k in self.UPDATABLE}
        if 'runner' in safe and safe['runner'] not in self.RUNNERS:
            return {'ok': False, 'error': tr('Runner invalide', 'Invalid runner')}
        previous = self.get(game_id)
        if previous and previous.get('launch_modes') is not None:
            from .launch_mode_library import update_mode_options
            return update_mode_options(self, previous, safe)
        return self.merge(game_id, safe)

    def reconcile_presence(self):
        """Refresh cheap local presence fields in one atomic library transaction.

        Missing files are never deleted here.  In particular, an unmounted external
        drive is marked ``offline`` so GameDeck does not turn a temporary mount issue
        into a destructive uninstall.
        """
        changed = {"count": 0, "present": 0, "offline": 0, "missing": 0, "degraded": 0, "unknown": 0}
        # One /proc/mounts snapshot for the whole pass, and no rewrite (+fsync) of
        # library.json when nothing changed. ``install_checked_at`` alone used to make every
        # row dirty, so each startup/resume rewrote the library even on a stable console.
        table = _mount_table()
        with self.store.lock:
            data = self.store._load_unlocked()
            for row in data:
                patch = installation_presence(row, home=self.home, mount_table=table)
                state = str(patch.get("installation_state") or "unknown")
                changed[state] = int(changed.get(state, 0)) + 1
                dirty = any(row.get(k) != v for k, v in patch.items() if k != "install_checked_at")
                if dirty:
                    row.update(patch)
                    changed["count"] += 1
            if changed["count"]:
                self.store._save_unlocked(data)
        return {"ok": True, **changed}

    def remap_catalog_ids(self, migrations):
        """Apply catalogue identity migrations in one atomic library transaction.

        Parser improvements can collapse many historical catalogue IDs at once. The
        old merge called ``merge`` per installed game, rewriting ``library.json`` for
        every row. One mutation keeps the same semantics while doing a single load,
        fsync and atomic replace.
        """
        mapping = {str(k): str(v) for k, v in dict(migrations or {}).items() if k and v and str(k) != str(v)}
        if not mapping:
            return {'ok': True, 'changed': 0}
        changed = {'count': 0}

        def fn(data):
            for row in data:
                old = str(row.get('catalog_id') or '')
                new = mapping.get(old)
                if new:
                    row['catalog_id'] = new
                    changed['count'] += 1

        self.store.mutate(fn)
        return {'ok': True, 'changed': changed['count']}
