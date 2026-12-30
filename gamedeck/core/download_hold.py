"""A direct download is held, then taken up again from the bytes already written.

Formerly only a torrent could be paused. A direct download could be cancelled, which threw its file
away, or left to run.

Holding stops the engine and keeps the file:

- aria2 is asked to leave. It writes its control file (``<file>.aria2``) before it goes, and the next start continues
  from it: the engine is always started with ``--continue=true``.
- the built-in engine leaves its loop between two blocks. Beside the file it keeps a note (``.<file>.gamedeck-part``)
  with the announced length and the validator of the first answer; the next start asks the server for the rest of that
  very file (``Range`` under ``If-Range``, see download_http_resume) and appends. A server that does not give it —
  another length, another validator, no range — is downloaded from its first byte, as before.

The same note serves a download cut by a reload of GameDeck: the file kept in the staging folder was opened again for
writing, so the volume in progress started over.

What lies on disk is given to an engine only when that engine can continue it. aria2 may reserve the whole length
when it starts: such a file without its control file would be taken for a finished one, so it is removed instead.
"""
import json
import os
from pathlib import Path

from .download_common import DownloadCancelled, DownloadInterrupted
from .user_context import safe_write_text
from .i18n import tr

PAUSED = 'Téléchargement en pause'
def paused(): return tr(PAUSED, 'Download paused')


class DownloadPaused(DownloadInterrupted):
    """Stopped on the user's request; what is written stays, as for a reload of GameDeck."""


def held(owner, did):
    return did in getattr(owner, '_held', ())


def hold(owner, did):
    """Ask one running download to stop and keep its file. True when an engine process was told."""
    owner.__dict__.setdefault('_held', set()).add(did)
    with owner._process_lock:
        proc = owner.processes.get(did)
    if proc is None or getattr(proc, 'returncode', None) is not None:
        return False
    try:
        proc.terminate()  # Not killed: aria2 needs the time to write its control file.
    except (ProcessLookupError, RuntimeError, OSError):
        return False
    return True


def release(owner, did):
    getattr(owner, '_held', set()).discard(did)


def stop_asked(owner, did):
    """Raise for a download the user cancelled or holds; called between two blocks, twice a second at most."""
    status = getattr(owner, 'status_of', lambda _did: None)(did)
    if (status if status is not None else (owner.get(did) or {}).get('status')) == 'cancelled':
        raise DownloadCancelled(tr('Téléchargement annulé', 'Download cancelled'))
    if held(owner, did):
        raise DownloadPaused(paused())


def control_path(target):
    return Path(str(target) + '.aria2')


def note_path(target):
    target = Path(target)
    return target.with_name('.' + target.name + '.gamedeck-part')


def handover_path(target):
    """The note of a file the built-in engine wrote, while aria2 tries to continue it."""
    target = Path(target)
    return target.with_name('.' + target.name + '.gamedeck-handover')


def leftovers(target):
    """The file and what the two engines keep beside it."""
    return (Path(target), control_path(target), note_path(target), handover_path(target))


def note(owner, target, total, tag):
    """Written when the built-in engine starts a file of a known length."""
    if not total:
        return
    text = json.dumps({'total': int(total), 'tag': str(tag or '')})
    try:
        if getattr(owner, 'user', None):
            owner.user.write_text(note_path(target), text, 0o600)
        else:
            safe_write_text(note_path(target), text, 0o600)
    except OSError:
        pass  # No note: the file is simply not continued.


def known(target):
    """``(offset, total, validator)`` when the file is the beginning of a download the built-in engine noted."""
    try:
        data = json.loads(note_path(target).read_text(encoding='utf-8'))
        total = int(data.get('total') or 0)
        size = Path(target).stat().st_size
        tag = str(data.get('tag') or '')
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    return (size, total, tag) if 0 < size < total else None


def _remove(*paths):
    for path in paths:
        try:
            path.unlink()
        except OSError:
            pass


def _hand_over(target):
    """The note, with the length of the file now, kept aside while aria2 tries: aria2 may write several parts of the
    file at once, so the note no longer describes it once aria2 wrote anything."""
    try:
        data = json.loads(note_path(target).read_text(encoding='utf-8'))
        data['size'] = Path(target).stat().st_size
        safe_write_text(handover_path(target), json.dumps(data), 0o600)
    except (OSError, ValueError, TypeError, AttributeError):
        pass


def take_back(target):
    """After a reload, aria2 was tried first on the file
    the built-in engine had written, refused the server's answer (exit 22, before any byte) and the fallback threw the
    file away. When aria2 left no control file and the file has exactly its length of the handover, nothing was
    written: the note is put back and the built-in engine asks for the rest. True when the file is kept."""
    target = Path(target)
    hand = handover_path(target)
    try:
        data = json.loads(hand.read_text(encoding='utf-8'))
        size, total = int(data.get('size') or 0), int(data.get('total') or 0)
        intact = (not control_path(target).exists() and target.is_file() and not target.is_symlink()
                  and 0 < size < total and target.stat().st_size == size)
        if intact:
            safe_write_text(note_path(target), json.dumps({'total': total, 'tag': str(data.get('tag') or '')}), 0o600)
    except (OSError, ValueError, TypeError, AttributeError):
        intact = False
    _remove(hand)
    return intact


def before_engine(target, engine):
    """Leave on disk only what ``engine`` can continue. Returns what the engine starts from: 'control', 'length' or ''."""
    target = Path(target)
    control, part = control_path(target), note_path(target)
    if engine == 'aria2':
        if control.is_file() and target.is_file():
            start = 'control'
        elif known(target):
            start = 'length'  # Written from its first byte on by the built-in engine: aria2 continues it by its length.
            _hand_over(target)   # Given back to the built-in engine if aria2 writes nothing
        else:
            start = ''
            _remove(target, control)
        _remove(part)  # From here the file is aria2's: the note no longer describes it.
        return start
    if control.exists():
        # A file aria2 began, continued after a reload by the built-in engine, used to be thrown away whole (The Lord of
        # the Rings: Return to Moria lost 2.4 GB of volume 3 after an update of GameDeck).
        # aria2's control file says which pieces are complete: the unbroken run of complete pieces from the start is kept,
        # the file is cut there, and the built-in engine asks for the rest. Without a readable control file, as before.
        if _keep_aria2_prefix(target, control):
            return 'length'
        _remove(target, control, part)  # A file of aria2, perhaps reserved in full: never appended to.
        return ''
    return 'length' if known(target) else ''


def aria2_prefix(control):
    """``(prefix, total)`` from an aria2 control file (``.aria2``, format of aria2's documentation, version 0 in the host's
    order or version 1 big-endian): the length of the unbroken run of complete pieces from the start of the file, and the
    file's whole length. ``(0, 0)`` when the file cannot be read."""
    import struct
    try:
        raw = Path(control).read_bytes()
        version = struct.unpack('>H', raw[:2])[0]
        e = '>' if version == 1 else '<'
        at = 6
        hash_len = struct.unpack(e + 'I', raw[at:at + 4])[0]; at += 4 + hash_len
        piece, total = struct.unpack(e + 'IQ', raw[at:at + 12]); at += 12 + 8   # upload length skipped
        bits_len = struct.unpack(e + 'I', raw[at:at + 4])[0]; at += 4
        bits = raw[at:at + bits_len]
        if not piece or not total or len(bits) != bits_len:
            return (0, 0)
    except (OSError, ValueError, struct.error):
        return (0, 0)
    done = 0
    for byte in bits:
        if byte == 0xFF:
            done += 8
            continue
        for shift in range(7, -1, -1):
            if byte >> shift & 1:
                done += 1
            else:
                break
        break
    return (min(done * piece, total), total)


def _keep_aria2_prefix(target, control):
    """The start of an aria2 file that is complete, kept for the built-in engine (a note says the whole length)."""
    prefix, total = aria2_prefix(control)
    try:
        if not (0 < prefix < total) or not target.is_file() or target.is_symlink() or target.stat().st_size < prefix:
            return False
        os.truncate(target, prefix)
        safe_write_text(note_path(target), json.dumps({'total': int(total), 'tag': ''}), 0o600)
    except OSError:
        return False
    _remove(control)
    return True


def continuable(target):
    """A download that ends on an error used to lose its volume (Medieval Dynasty: volume 3 continued by the built-in
    engine, then « HTTP 403 » — the hoster's link had expired — and the volume was gone from the staging folder). One that ends
    on an error keeps a file one of the engines can take up again, the built-in engine by its note or aria2 by its control
    file; the job asked again then goes on from it instead of from zero."""
    target = Path(target)
    try:
        if not target.is_file() or target.is_symlink():
            return False
    except OSError:
        return False
    if handover_path(target).exists():
        take_back(target)   # aria2 was trying a file of the built-in engine and wrote nothing: its note comes back
    if known(target):
        return True
    control = control_path(target)
    return control.is_file() and aria2_prefix(control)[0] > 0


__all__ = ['DownloadPaused', 'PAUSED', 'aria2_prefix', 'continuable', 'paused', 'before_engine', 'control_path', 'handover_path', 'held', 'hold', 'known', 'leftovers',
           'note', 'note_path', 'release', 'stop_asked', 'take_back']
