"""Text that came from a disk in an older encoding.

Linux file names are bytes. Python hands a name that is not valid UTF-8 as text carrying lone surrogates
(``Pok\\udce9mon`` for a folder an old archive left in Latin-1). That text opens the file again — it must be kept as it
is wherever it is a path — but it cannot be encoded strictly: every ``.encode`` on it raised, and one such folder
made a whole local source fail.
"""
import json
import os
import re

_LONE = re.compile('[\ud800-\udfff]')


def dumps(value, **options):
    """`json.dumps` that keeps every character readable and whose result can always be written — to a file, a
    database, a socket. A lone surrogate, the one character none of them takes, stays the JSON escape it is: read
    back, the value is the very same. (One title cut in the middle of an emoji kept the whole catalogue from being
    indexed: SQLite refused the row, every reading went back to the full file — found.)"""
    text = json.dumps(value, ensure_ascii=False, **options)
    return text.encode('utf-8', 'backslashreplace').decode('utf-8') if _LONE.search(text) else text


def stable_bytes(text):
    """Bytes to hash or to measure: the usual UTF-8 for ordinary text, and never an exception."""
    return str(text).encode('utf-8', 'surrogatepass')


def path_bytes(text):
    """Bytes of a text that names files — a launcher script, a configuration: the names as they are on the disk."""
    try:
        return str(text).encode('utf-8', 'surrogateescape')
    except UnicodeEncodeError:
        return str(text).encode('utf-8', 'backslashreplace')


def readable(text):
    """The same text for a person to read: undecodable bytes are read as Windows-1252, where such names come from."""
    text = str(text or '')
    try:
        text.encode('utf-8')
        return text
    except UnicodeEncodeError:
        pass
    try:
        raw = os.fsencode(text)
    except (UnicodeEncodeError, ValueError):
        return text.encode('utf-8', 'replace').decode('utf-8')
    out = []
    for piece in raw.split(b' '):  # word by word: a name may mix encodings
        try: out.append(piece.decode('utf-8'))
        except UnicodeDecodeError: out.append(piece.decode('cp1252', 'replace'))
    return ' '.join(out)


def is_file(path):
    """Whether ``path`` is a file, for a path that came from outside. Python 3.11 raises on a name that is too long or
    that cannot be encoded, where a newer Python answers False: an RPC given such a path raised."""
    try:
        return os.path.isfile(str(path))
    except (OSError, ValueError):
        return False
