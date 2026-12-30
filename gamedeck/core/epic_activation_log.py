"""An Epic device sign-in a game only writes in its log is handed to GameDeck's QR card.

Hello Engineer · Online-Fix stays on a white screen; its log waits
for an Epic device authorisation (`epicgames.com/activate` and a code) and nothing on screen says so. Games that open the
page go through the launcher's page opener; this one does not open anything.

The launcher's watcher (fix_credits_close) calls `scan` every few seconds during the first minutes of a launch: the
processes of this launch tell where their Wine prefix is; the Unreal (`Saved/Logs/*.log`) and Unity (`Player.log`) logs
changed since the launch are read from their end; an activation found there is written where the page opener writes
(`GD_SIGN_IN`, memory only, 0600). Only the address is kept; the log itself is never copied.

Standalone on purpose: the watcher runs it with `python3 -I`, without GameDeck.
"""
import os
import re
from pathlib import Path

TAIL = 64 * 1024
MAX_FILES = 24
_URL = re.compile(r'https://(?:www\.)?epicgames\.com/activate\?userCode=([A-Za-z0-9]{4,32})\b')
_BARE = re.compile(r'(?:https://)?(?:www\.)?epicgames\.com/activate\b(?P<rest>.{0,240})', re.S)
_CODE = re.compile(r'(?:user\s*code|code)\W{0,6}([A-Z0-9]{4,12})\b', re.I)
# Abiotic Factor polls Epic's device sign-in (`authorization_pending`) but writes its address
# as `<Redacted>`: no QR can be made; the card then says an Epic account is asked instead of leaving a black screen.
_WAITING = re.compile(r'errors\.com\.epicgames\.account\.oauth\.authorization_pending')
HIDDEN = 'epic:hidden'


def activation(text):
    """The activation address found in a log's text, else ''."""
    found = _URL.findall(text)
    if found:
        return f'https://www.epicgames.com/activate?userCode={found[-1]}'
    for m in reversed(list(_BARE.finditer(text))):
        code = _CODE.search(m.group('rest'))
        if code:
            return f'https://www.epicgames.com/activate?userCode={code.group(1)}'
    return ''


def waiting_hidden(text):
    """True when the log shows the game waiting for an Epic device sign-in whose address it does not show."""
    return bool(_WAITING.search(text)) and not activation(text)


def _ppid(pid, proc):
    try:
        with open(f'{proc}/{pid}/stat', 'rb') as f:
            stat = f.read(4096).decode(errors='replace')
        return int(stat[stat.rindex(')') + 2:].split()[1])
    except (OSError, ValueError, IndexError):
        return 0


def launch_pids(scope, proc='/proc'):
    """The processes below the launch's owners (the launcher, and Steam's reaper when there is one)."""
    owners = set(scope)
    try:
        pids = [int(p) for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return []
    found = []
    for pid in pids:
        cur, hops = pid, 0
        while cur > 1 and hops < 64:
            if cur in owners:
                found.append(pid)
                break
            cur, hops = _ppid(cur, proc), hops + 1
    return found


def prefixes(pids, proc='/proc'):
    roots = set()
    for pid in pids[:400]:
        try:
            with open(f'{proc}/{pid}/environ', 'rb') as f:
                env = dict(item.split(b'=', 1) for item in f.read(256 * 1024).split(b'\0') if b'=' in item)
        except OSError:
            continue
        prefix = env.get(b'WINEPREFIX') or (env.get(b'STEAM_COMPAT_DATA_PATH', b'') and env[b'STEAM_COMPAT_DATA_PATH'] + b'/pfx')
        if prefix:
            roots.add(Path(prefix.decode(errors='replace')))
    return sorted(roots)


def log_files(prefix, since):
    user = Path(prefix) / 'drive_c' / 'users' / 'steamuser'
    patterns = ('AppData/Local/*/Saved/Logs/*.log', 'AppData/Local/*/*/Saved/Logs/*.log', 'AppData/LocalLow/*/*/Player.log')
    files = []
    for pattern in patterns:
        try:
            for path in user.glob(pattern):
                st = path.lstat()
                if path.is_file() and not path.is_symlink() and st.st_mtime >= since:
                    files.append((st.st_mtime, path))
        except OSError:
            continue
    return [p for _, p in sorted(files, reverse=True)[:MAX_FILES]]


def _tail(path):
    try:
        with open(path, 'rb') as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - TAIL))
            return f.read().decode('utf-8', 'replace')
    except OSError:
        return ''


def drop(url, target):
    """Writes the address for GameDeck's card (0600, replaced atomically); False when it cannot."""
    if not url or not target:
        return False
    path = Path(target)
    if path.is_symlink():
        return False
    tmp = path.with_name(path.name + '.tmp')
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        with os.fdopen(fd, 'w') as out:
            out.write(url + '\n')
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def scan(scope, since, target, seen, proc='/proc'):
    """One look at this launch's logs; returns the address handed to the card, or ''. ``seen`` keeps what was handed."""
    for prefix in prefixes(launch_pids(scope, proc), proc):
        for path in log_files(prefix, since):
            text = _tail(path)
            url = activation(text) or (HIDDEN if waiting_hidden(text) else '')
            if url and url not in seen and drop(url, target):
                seen.add(url)
                return url
    return ''


__all__ = ['HIDDEN', 'activation', 'drop', 'launch_pids', 'log_files', 'prefixes', 'scan', 'waiting_hidden']
