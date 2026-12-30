"""An Epic sign-in a game is waiting for, shown as a QR so the player can sign in on a phone.

Ranch Simulator and ContractVille (RedpointEOS, EOSCore) stop before
their menu on an Epic sign-in. Under a GameDeck launch the page opens in Steam's browser; its address carries a
`user_code` and no return address — Epic's device sign-in, which any device can complete while the game waits. Typing
an e-mail and a password with a controller is the hard part, so a QR lets the player do it on a phone.

The launcher's page opener drops such an address, and only such an address (an `epicgames.com` page with a
`user_code`), in the player's runtime folder (`$XDG_RUNTIME_DIR`, memory only, 0600), one file per game, replaced by
the next request. It is read here when the interface asks, never logged, and removed when the player closes the card
or after ten minutes (a device code does not live longer).
"""
import os
import re
import stat
import time
from pathlib import Path
from .i18n import tr

PREFIX, SUFFIX = 'gamedeck-sign-in-', '.url'
TTL = 600
MAX_BYTES = 4096
# The game asks `/activate?userCode=…`; the browser then shows `/id/login?…&user_code=…`
_URL = re.compile(r'^https://(?:[a-z0-9-]+\.)*epicgames\.com/[^\s"<>?]*\?(?:[^\s"<>]*&)?(?:user_code|userCode)=[A-Za-z0-9-]{4,32}(?:&[^\s"<>]*)?$')
_KEY = re.compile(r'^[A-Za-z0-9_.-]{1,96}$')
# Written by the log watcher when the game waits for Epic without showing the address.
HIDDEN = 'epic:hidden'
# Written by the launch watcher when the game runs for minutes without any window (launch_no_window).
NO_WINDOW = 'window:none'


def runtime_dir(steam):
    user = getattr(steam, 'user', None)
    return Path(getattr(user, 'runtime', '') or f'/run/user/{os.geteuid()}')


def _read(path):
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    except OSError:
        return None, None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return None, None
        return os.read(fd, MAX_BYTES + 1).decode('utf-8', 'replace'), info
    except OSError:
        return None, None
    finally:
        os.close(fd)


def _forget(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def waiting(folder):
    """Whether any request file is there at all — asked every 8 s, in game too; almost always none."""
    try:
        return next(Path(folder).glob(PREFIX + '*' + SUFFIX), None) is not None
    except OSError:
        return False


def pending(folder, titles, now=time.time):
    """The sign-ins games are waiting for: [{key, game_id, title, url, asked_at, expires_at}], newest first.
    ``titles``: {runtime key: (game id, title)}."""
    rows = []
    try:
        paths = sorted(Path(folder).glob(PREFIX + '*' + SUFFIX))[:32]
    except OSError:
        return rows
    for path in paths:
        key = path.name[len(PREFIX):-len(SUFFIX)]
        text, info = _read(path)
        if text is None or not _KEY.match(key):
            continue
        url = text.strip().splitlines()[0] if text.strip() else ''
        if len(text) > MAX_BYTES or not (_URL.match(url) or url in (HIDDEN, NO_WINDOW)) or now() - info.st_mtime > TTL:
            _forget(path)
            continue
        game_id, title = titles.get(key, ('', ''))
        asked = int(info.st_mtime)
        rows.append({'key': key, 'game_id': game_id, 'title': title or tr('Un jeu', 'A game'), 'url': '' if url in (HIDDEN, NO_WINDOW) else url,
                     'asked_at': asked, 'expires_at': asked + TTL, 'hidden': url == HIDDEN, 'no_window': url == NO_WINDOW})
    rows.sort(key=lambda row: -row['asked_at'])
    return rows


def dismiss(folder, key):
    if not _KEY.match(str(key or '')):
        return {'ok': False, 'error': tr('Clé invalide', 'Invalid key')}
    _forget(Path(folder) / f'{PREFIX}{key}{SUFFIX}')
    return {'ok': True}


__all__ = ['HIDDEN', 'NO_WINDOW', 'PREFIX', 'SUFFIX', 'TTL', 'dismiss', 'pending', 'runtime_dir', 'waiting']
