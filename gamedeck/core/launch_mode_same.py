"""Whether a plan of modes kept from an earlier start still describes the files that are there.

A mode's snapshot holds the device number of its file and of the game's folder. On btrfs the number of a subvolume
is given anew at each mount: after a restart every plan kept differed from the files it described. The game was
taken for modified, no mode could be chosen and its launch ended at once; an association with a community launcher
was « to configure again ». Read on a console: 55 before the restart, 37 after.

The device number is left out of the comparison, and with it the revision, which covers it. What tells a file
from another one is still compared: inode, size, both times, the hash of its header — and everything else of the plan.
"""


def placed_mode(row):
    """A mode without the device numbers of its snapshot."""
    snapshot = row['snapshot']
    return {**row, 'snapshot': {**snapshot, 'root': snapshot['root'][1:], 'file': snapshot['file'][1:]}}


def same_plan(kept, fresh):
    """True when both plans are equal, or differ only by the device numbers of their snapshots."""
    if kept == fresh:
        return True
    try:
        return ({**kept, 'revision': None, 'modes': [placed_mode(row) for row in kept['modes']]}
                == {**fresh, 'revision': None, 'modes': [placed_mode(row) for row in fresh['modes']]})
    except (TypeError, KeyError, IndexError):
        return False
