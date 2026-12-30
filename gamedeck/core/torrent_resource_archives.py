"""Archives that are a game's data, not ways to install it."""
_PROGRAMS=('windows-executable','native-executable','native-wrapper')


def drop_resource_archives(rows):
    """Archives deep inside an unpacked game are its data, not ways to install it: Don't Starve Together (portable)
    offered its 2 client programs among 3 243 `data/anim/*.zip`, an 855 KB answer.
    When a game program is present, archives two folders or more below the payload root leave the list; those near
    the root (a release's own archives) stay. Removed in place; returns how many."""
    if not any(r.get('kind') in _PROGRAMS and r.get('installable') is not False for r in rows):
        return 0
    keep=[r for r in rows if r.get('kind')!='archive' or r.get('recipe_match') or str(r.get('relative') or '').count('/')<2]
    dropped=len(rows)-len(keep);rows[:]=keep
    return dropped
