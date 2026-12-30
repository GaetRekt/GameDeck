"""The start of a file received from one mirror, continued from another.

Going to the next mirror removed what was written: 40 GB of 50 lost because the Wi-Fi fell for a few seconds and the
version had a second link. The file is now kept aside with a mark. Before an engine continues it from the new link, the
new link is asked for the last mebibyte already written: the same length of the whole file and the same bytes at the same
place say that it is the same file, and the transfer goes on from there. Another length, other bytes or no partial
answer: the file starts again, as before. No answer at all decides nothing: the file stays for the next attempt.
"""
import http.client
import json
import urllib.error
import urllib.request
from pathlib import Path

from . import download_hold as hold, download_http_resume as resume
from .network_redirect import https_opener_factory
from .tls_trust import open_verified
from .user_context import safe_write_text

OVERLAP = 1024 * 1024
SMALLEST = 4 * 1024 * 1024   # Below, starting again costs less than asking
MARK = 'other_mirror'


def kept_bytes(target):
    """How many bytes of the file an engine can go on from; 0 when none. Nothing on disk is changed."""
    target = Path(target)
    try:
        if not target.is_file() or target.is_symlink():
            return 0
    except OSError:
        return 0
    noted = hold.known(target)
    return noted[0] if noted else hold.aria2_prefix(hold.control_path(target))[0]


def _note(target):
    try:
        data = json.loads(hold.note_path(target).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def keep_for_another(target):
    """Called before another mirror is tried. True when the start of the file is kept, marked as « to be compared »."""
    target = Path(target)
    if hold.handover_path(target).exists():
        hold.take_back(target)
    if hold.control_path(target).exists() and not hold._keep_aria2_prefix(target, hold.control_path(target)):
        return False
    known = hold.known(target)
    if not known or known[0] < SMALLEST:
        return False
    try:
        safe_write_text(hold.note_path(target), json.dumps({'total': known[1], 'tag': '', MARK: True}), 0o600)
    except OSError:
        return False
    return True


def _remove(target):
    for path in hold.leftovers(target):
        try:
            path.unlink()
        except OSError:
            pass


def keep_or_remove(target):
    """The start of the file kept for the next mirror, else everything of it removed, as an engine left it."""
    if not keep_for_another(target):
        _remove(target)


def _same_file(url, headers, target, size, total):
    start = size - OVERLAP
    request = urllib.request.Request(url, headers={'User-Agent': 'GameDeck/2.2', **dict(headers or {}), 'Range': f'bytes={start}-{size - 1}'})
    build, last_url = https_opener_factory(url)
    with open_verified(build, request, timeout=30, failed_url=last_url) as response:
        if int(response.getcode() or 0) != 206:
            return False
        said = resume._CONTENT_RANGE.match(str(response.headers.get('Content-Range') or '').strip())
        if not said or int(said.group(1)) != start or said.group(3) != str(total):
            return False
        theirs = response.read(OVERLAP + 1)
    with open(target, 'rb') as file:
        file.seek(start)
        return len(theirs) == OVERLAP and theirs == file.read(OVERLAP)


def settle(url, headers, target):
    """Before an engine starts: '' when nothing was marked, 'same' when the file goes on from this link, 'other' when it
    was removed. Raises when the link did not answer, and the file is left as it is."""
    target = Path(target)
    if not _note(target).get(MARK):
        return ''
    known = hold.known(target)
    try:
        same = bool(known) and known[0] >= OVERLAP and _same_file(url, headers, target, known[0], known[1])
    except urllib.error.HTTPError as exc:
        if exc.code != 416:   # A refused link is no proof that the file is another one
            raise
        same = False
    except (ValueError, http.client.HTTPException) as exc:
        raise ConnectionError(f'{type(exc).__name__} while comparing the mirror') from exc
    if same:
        safe_write_text(hold.note_path(target), json.dumps({'total': known[1], 'tag': ''}), 0o600)
        return 'same'
    _remove(target)
    return 'other'


__all__ = ['keep_for_another', 'keep_or_remove', 'kept_bytes', 'settle']
