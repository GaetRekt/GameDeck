"""Undo one launcher association: its record, generated wrapper and the wrapper's plan/mode files. Nothing else.

The base game, its saves and prefix, the launcher's private client space (account, profiles)
and every other association are left untouched. The Steam shortcut belongs to the frontend,
which removes it only when Steam still reports this exact wrapper.
"""
import os
import re
from pathlib import Path
from .i18n import tr


def remove(service, pid, account_id):
    if not isinstance(pid, str) or not re.fullmatch(r'community-[0-9a-f]{24}', pid):
        raise ValueError(tr('Association invalide', 'Invalid association'))
    if type(account_id) is not int or not 0 < account_id <= 0xffffffff:
        raise ValueError(tr('Compte Steam actif requis', 'Active Steam account required'))
    wrapper = Path(service.app.steam.launcher_dir) / (pid + '.sh')
    with service.lock, service.store.lock:
        state = service.store.load()
        row = state.get(pid)
        if not isinstance(row, dict):
            raise ValueError(tr('Association introuvable', 'Association not found'))
        shortcuts = row.get('shortcuts') if isinstance(row.get('shortcuts'), dict) else {}
        app_id = shortcuts.get(str(account_id))
        app_id = app_id if type(app_id) is int and 0x80000000 <= app_id <= 0xffffffff else None
        # Another Steam account of this machine still uses the association: only this account leaves it.
        others = {k: v for k, v in shortcuts.items() if k != str(account_id)}
        if others:
            row['shortcuts'] = others
            (row.get('pending_shortcuts') or {}).pop(str(account_id), None)
        else:
            state.pop(pid)
        service.store.save(state)
    removed_wrapper = False
    if not others:
        # Regular files only, never through a link: the wrapper and its two companions are generated, not user data.
        for path in (wrapper, wrapper.with_suffix('.plan.json'), wrapper.with_suffix('.modes.json')):
            try:
                if path.is_file() and not path.is_symlink():
                    os.unlink(path)
                    removed_wrapper = removed_wrapper or path == wrapper
            except OSError:
                pass
    return {'ok': True, 'pair_id': pid, 'app_id': app_id, 'launcher': str(wrapper),
            'association_removed': not others, 'wrapper_removed': removed_wrapper}
