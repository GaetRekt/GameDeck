"""What an installer has put in the game's folder so far: a measured size and speed, never a percentage.

A FitGirl setup run silently gives no progress of its own: for its whole unpacking the Downloads page said
« Progression non fournie » beside a still-looking bar, and nothing on it moved (Dead Cells: the folder grew 1.64 → 1.83 GB in 30 s, 2.17 GB at the end). The folder is measured at most every five
seconds by a bounded walk that follows no link and stays on the folder's device; an incomplete walk gives nothing.
"""
import os
import stat
import time

EVERY_S, MAX_ENTRIES, MAX_S = 5.0, 50000, 0.5


def folder_bytes(path, max_entries=MAX_ENTRIES, budget=MAX_S, clock=time.monotonic):
    """`(bytes, complete)`: complete is False when the walk stopped at one of its bounds."""
    try:
        top = os.lstat(path)
    except (OSError, TypeError, ValueError):
        return 0, False
    if not stat.S_ISDIR(top.st_mode):
        return 0, False
    total, seen, pending, start = 0, 0, [path], clock()
    while pending:
        if seen >= max_entries or clock() - start > budget:
            return total, False
        try:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    seen += 1
                    if seen > max_entries:
                        return total, False
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if info.st_dev != top.st_dev:
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        pending.append(entry.path)
                    elif stat.S_ISREG(info.st_mode):
                        total += info.st_size
        except OSError:
            continue
    return total, True


class WrittenWatch:
    def __init__(self, path, clock=time.monotonic):
        self.path, self.clock, self.at, self.size = path, clock, None, None

    def fields(self):
        """Job fields for one heartbeat: `install_bytes_done`, then `install_speed` once two sizes are known."""
        now = self.clock()
        if self.at is not None and now - self.at < EVERY_S:
            return {}
        size, complete = folder_bytes(self.path, clock=self.clock)
        previous, before = self.size, self.at
        self.at = now
        if not complete:
            return {}
        self.size = size
        fields = {'install_bytes_done': size}
        if previous is not None and before is not None and now > before:
            fields['install_speed'] = max(0, round((size - previous) / (now - before)))
        return fields
