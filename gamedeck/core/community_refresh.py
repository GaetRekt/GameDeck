"""After an association is configured again, the launchers already created for it say the same thing.

Measured on a console: multiplayer data added to an installed World at War, the Plutonium association
configured again — it then listed « Multijoueur » — but the launcher of the existing Steam shortcut still carried the
two old modes, and « Jouer » ended at once without showing anything. A launcher was only written when its shortcut
was created; it is now written again for every shortcut the association already has.
"""


def refresh(service, pid):
    """Write again the launcher of each Steam shortcut of this association. A launcher that cannot be written now is left as it was."""
    row = service.cb._state().get(pid) if isinstance(pid, str) else None
    shortcuts = row.get('shortcuts') if isinstance(row, dict) else None
    done = 0
    for account in list(shortcuts) if isinstance(shortcuts, dict) else []:
        try:
            service.payload(pid, int(account))
            done += 1
        except (ValueError, OSError, TypeError, KeyError):
            continue
    return {'ok': True, 'refreshed': done}
