"""Streaming, bounded-memory JSON parsing of large files.

``cooperative_json_loads`` still needs the whole document as one ``str``.  For a
450 MiB GameSourceHub manifest that string alone is 450 MiB — and up to 1.8 GiB when a
single title contains a character outside Latin-1, because CPython stores the whole
string with the widest character's width.  This parser reads the file in chunks and
decodes it incrementally; only the current chunk and the element being decoded are held
as text.

Structure handled natively (everything else is delegated to the standard scanner):

* the root object's members are parsed one at a time;
* members whose value is an array (``items``, ``games``…) are decoded element by element,
  with the GIL offered back between small slices;
* each element may be passed to ``element_hook(key, value, text, doc)``, which returns
  the value to keep or :data:`DROP` to keep nothing (streaming consumers: snapshot spool,
  item counters, in-place normalisation).

Values are identical to ``json.loads``; object keys are shared across elements exactly
like the C scanner shares them within one call.  Invalid input raises
``json.JSONDecodeError`` (a ``ValueError``), invalid UTF-8 ``UnicodeDecodeError``.
"""
from __future__ import annotations

import codecs
import json
import re
import time
from json.decoder import WHITESPACE, scanstring

from .catalog_perf import defer_cyclic_gc
from .i18n import tr

DROP = object()


class StreamedDocument(dict):
    """Root object built by this parser: a fresh tree exclusively owned by the caller,
    who may therefore consume it in place (``pop`` its big arrays while building rows)."""
CHUNK_BYTES = 1024 * 1024  # measured: 4 MiB chunks held the GIL up to ~80 ms under memory growth
MAX_ELEMENT_CHARS = 256 * 1024 * 1024
_SLICE = 64
_ws = WHITESPACE.match
# A number cut by the window looks complete to the scanner (``-2.`` of ``-2.5`` decodes
# as ``-2``): when only number characters follow, the token may continue.
_NUMBER_TAIL = re.compile(r'[0-9eE.+\-]*\Z')


class _Source:
    """Incrementally decoded text window over a binary file object."""

    def __init__(self, fh, encoding, chunk_bytes):
        self.fh = fh
        self.decoder = codecs.getincrementaldecoder(encoding)('strict')
        self.chunk = max(4096, int(chunk_bytes))
        self.buf = ''
        self.pos = 0
        self.eof = False
        self.consumed = 0   # characters dropped from the front of the window

    def more(self, want=0):
        """Append at least one chunk (``want`` chars when growing for a big element)."""
        if self.eof:
            return False
        if self.pos:
            self.consumed += self.pos
            self.buf = self.buf[self.pos:]
            self.pos = 0
        size = max(self.chunk, int(want))
        data = self.fh.read(size)
        if not data:
            self.buf += self.decoder.decode(b'', final=True)
            self.eof = True
        else:
            self.buf += self.decoder.decode(data)
        time.sleep(0)
        return True

    def error(self, msg, pos=None):
        at = self.pos if pos is None else pos
        return json.JSONDecodeError(msg, self.buf, at)

    def skip_ws(self):
        while True:
            self.pos = _ws(self.buf, self.pos).end()
            if self.pos < len(self.buf) or self.eof:
                return
            self.more()

    def peek(self):
        self.skip_ws()
        return self.buf[self.pos] if self.pos < len(self.buf) else ''

    def decode(self, fn):
        """Run ``fn(buf, pos) -> (value, end)``; on a value cut by the window, read more.

        A value is accepted only with lookahead proving it is complete (or at EOF): a
        number truncated by the window (``12`` of ``123``) must never be accepted.
        """
        while True:
            self.skip_ws()
            try:
                value, end = fn(self.buf, self.pos)
            except (ValueError, IndexError, StopIteration) as exc:
                if self.eof:
                    if isinstance(exc, json.JSONDecodeError):
                        raise
                    raise self.error(tr(f'Catalogue illisible ({type(exc).__name__})', f'Unreadable catalogue ({type(exc).__name__})')) from exc
                value = end = None
            if end is not None and (self.eof or (end < len(self.buf) and not (
                    type(value) in (int, float) and _NUMBER_TAIL.match(self.buf, end)))):
                return value, end
            pending = len(self.buf) - self.pos
            if pending > MAX_ELEMENT_CHARS:
                raise self.error(tr('Une entrée du catalogue est trop grande', 'An entry of the catalogue is too large'))
            self.more(want=pending * 2)


def _object_member_values(src, dec, intern, element_hook, doc, top):
    """Parse an object whose opening brace is at ``src.pos``."""
    src.pos += 1
    out = doc if top else {}
    if src.peek() == '}':
        src.pos += 1
        return out
    count = 0
    while True:
        if src.peek() != '"':
            raise src.error('Expecting property name enclosed in double quotes')
        key, end = src.decode(lambda b, p: scanstring(b, p + 1))
        src.pos = end
        key = intern(key, key)
        if src.peek() != ':':
            raise src.error("Expecting ':' delimiter")
        src.pos += 1
        ch = src.peek()
        if top and ch == '[':
            value = _stream_array(src, dec, element_hook, key, doc)
        elif top and ch == '{':
            value = _object_member_values(src, dec, intern, None, None, False)
        else:
            value, end = src.decode(dec.raw_decode)
            src.pos = end
        out[key] = value
        count += 1
        if not count % _SLICE:
            time.sleep(0)
        ch = src.peek()
        if ch == '}':
            src.pos += 1
            return out
        if ch != ',':
            raise src.error("Expecting ',' delimiter")
        src.pos += 1


def _stream_array(src, dec, element_hook, key, doc):
    src.pos += 1
    out = []
    if src.peek() == ']':
        src.pos += 1
        return out
    count = 0
    while True:
        value, end = src.decode(dec.raw_decode)
        start = src.pos   # decode() leaves pos on the value start (after any window shift)
        src.pos = end
        if element_hook is not None:
            value = element_hook(key, value, src.buf[start:end], doc)
        if value is not DROP:
            out.append(value)
        count += 1
        if not count % _SLICE:
            time.sleep(0)
        ch = src.peek()
        if ch == ']':
            src.pos += 1
            return out
        if ch != ',':
            raise src.error("Expecting ',' delimiter")
        src.pos += 1


def load_json_stream(fh, *, encoding='utf-8', element_hook=None, chunk_bytes=CHUNK_BYTES):
    """Parse the JSON document read from binary file object ``fh``."""
    src = _Source(fh, encoding, chunk_bytes)
    memo = {}
    intern = memo.setdefault
    dec = json.JSONDecoder(object_pairs_hook=lambda pairs: {intern(k, k): v for k, v in pairs})
    with defer_cyclic_gc():
        ch = src.peek()
        if ch == '{':
            value = _object_member_values(src, dec, intern, element_hook, StreamedDocument(), True)
        elif ch == '[':
            value = _stream_array(src, dec, element_hook, None, None)
        elif not ch:
            raise src.error('Expecting value')
        else:
            value, end = src.decode(dec.raw_decode)
            src.pos = end
        src.skip_ws()
        if src.pos < len(src.buf):
            raise src.error('Extra data')
    return value


def load_json_file(path, *, encoding='utf-8', max_bytes=None, element_hook=None, opener=None):
    """Stream-parse ``path``.  ``opener(path, max_bytes)`` may enforce a safe open."""
    if opener is not None:
        fh = opener(path, max_bytes)
    else:
        fh = open(path, 'rb')
    with fh:
        if max_bytes is not None:
            import os
            size = os.fstat(fh.fileno()).st_size
            if size > int(max_bytes):
                raise OSError(tr(f'Fichier du catalogue trop grand ({size} octets > {int(max_bytes)})', f'Catalogue file too large ({size} bytes > {int(max_bytes)})'))
        return load_json_stream(fh, encoding=encoding, element_hook=element_hook)


__all__ = ['DROP', 'StreamedDocument', 'load_json_file', 'load_json_stream']
