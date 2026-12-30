#!/usr/bin/env python3
"""What a standalone client's Steam shortcut runs: `python3 -I community_standalone_start.py --space <dir> --content <id>`.

It reads the recipe again in GameDeck's local table, consumes the join ticket when there is one, builds the argument
list and the environment, then replaces itself with the client (`os.execv`): no shell, no argument from outside. What
Steam appends after the two options (launch options) is ignored. The ticket is removed before anything starts, and
only an address of the public kind written less than 90 s ago becomes the recipe's join argument.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TICKET, TICKET_AGE = 'join.json', 90.0
SPACE = re.compile(r'community-[0-9a-f]{24}')


def fuse_available(dev='/dev/fuse', libraries=('/usr/lib/libfuse.so.2', '/usr/lib64/libfuse.so.2', '/usr/lib/x86_64-linux-gnu/libfuse.so.2')):
    return os.path.exists(dev) and any(os.path.exists(path) for path in libraries)


def ticket(space, now=None):
    """The address of a fresh join ticket, or ''. The ticket is gone afterwards, refused or not."""
    from gamedeck.core.community_join import ADDRESS, address
    path = Path(space) / TICKET
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        with os.fdopen(fd, 'rb') as stream:
            raw = stream.read(4097)
    except OSError:
        return ''
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    try:
        data = json.loads(raw) if len(raw) <= 4096 else None
    except ValueError:
        return ''
    if not isinstance(data, dict) or not isinstance(data.get('address'), str) or type(data.get('at')) not in (int, float):
        return ''
    age = (time.time() if now is None else now) - data['at']
    match = ADDRESS.fullmatch(data['address'])
    if not 0 <= age <= TICKET_AGE or not match:
        return ''
    host, port = data['address'].rsplit(':', 1)
    return address(host, int(port))


def plan(space, key, now=None, fuse=None):
    """(argv, working folder) for this space and content; ValueError when the space is not the content's."""
    from gamedeck.core import community_standalone_recipes as recipes
    from gamedeck.core.community_standalone_job import receipt, KIND
    recipe = recipes.content(key)
    space = Path(space)
    owned = receipt(space)
    if not SPACE.fullmatch(space.name) or owned.get('kind') != KIND or owned.get('pair_id') != space.name or owned.get('content') != key:
        raise ValueError('space')
    joined = ticket(space, now)
    from gamedeck.core import community_standalone_odamex as odamex, community_standalone_oldunreal as oldunreal, community_standalone_openra as openra
    from gamedeck.core import community_standalone_toontown as toontown
    steps = {'appimage': openra, 'flatpak': odamex, 'flatpakref': toontown, 'oldunreal': oldunreal}.get(recipe['kind'])
    if steps is None:
        raise ValueError('kind')
    argv = steps.arguments(space, recipe, fuse_available() if fuse is None else fuse) if steps is openra else steps.arguments(space, recipe)
    argv, folder = argv if isinstance(argv, tuple) else (argv, str(space))   # OldUnreal: started from its System folder
    if joined:
        argv += recipe['join'].format(a=joined).split(' ')   # « -connect a.b.c.d:port »: two arguments
    return argv, folder


def main(args=None, execv=os.execv, chdir=os.chdir):
    args = list(sys.argv[1:] if args is None else args)
    try:
        space, key = args[args.index('--space') + 1], args[args.index('--content') + 1]
    except (ValueError, IndexError):
        print('GameDeck: --space and --content needed', file=sys.stderr)
        return 2
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    try:
        argv, folder = plan(space, key)
    except ValueError:
        print('GameDeck: this client is not installed as expected; install it again from the Launchers screen', file=sys.stderr)
        return 1
    chdir(folder)
    execv(argv[0], argv)
    return 0


if __name__ == '__main__':
    sys.exit(main())
