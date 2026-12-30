"""A direct download cut before its announced length asks for the rest instead of starting again.

Measured on a console: a 52 GB archive stopped at 34 %, then at 16 %, then went on a
third time, each attempt from its first byte — the partial file is removed between two attempts on the same link.

The rest is taken only when the server answers 206 from the byte already written and for the same total length, under
the validator of the first answer when it gave one (``If-Range``): a file replaced meanwhile is never glued to the
old half. Anything else leaves the transfer where the previous code left it — « Téléchargement incomplet ».
"""
import http.client
import io
import re
import urllib.request

RESUMES = 20
WAITS = (2, 5, 10, 20)
_CONTENT_RANGE = re.compile(r'^bytes[ =]+(\d+)\s*-\s*(\d*)\s*/\s*(\d+|\*)$', re.I)


def _range_of(response, total):
    """``(start, whole, said)`` of a partial answer: where it begins, the length of the whole file, and what the server
    wrote. A total given as ``*``, a range without its last byte, or no ``Content-Range`` at all, is completed from
    ``Content-Length``, which must then be exactly what is left of the file.

    Mail Cloud answers the request for the rest of a 931 MB file from byte 146 800 640 with
    ``Content-Range: bytes 146800640-/931637720`` — no last byte — and ``Content-Length: 784837080``, which is the rest
    to the byte. Read strictly, that answer was refused and the file started again."""
    said = str(response.headers.get('Content-Range') or '').strip()
    try:
        length = int(response.headers.get('Content-Length') or -1)
    except (TypeError, ValueError):
        length = -1
    match = _CONTENT_RANGE.match(said)
    shown = re.sub(r'[^0-9A-Za-z =/*-]', '?', said)[:60] + f' · longueur {length}'
    if not match:
        return (total - length if not said and 0 < length < total else -1), total, shown
    start = int(match.group(1))
    whole = int(match.group(3)) if match.group(3) != '*' else start + length
    if not match.group(2) and start + length != whole:
        return -1, whole, shown
    return start, whole, shown


def validator(headers):
    """A strong ETag, else Last-Modified, else nothing: a weak ETag does not identify the bytes."""
    etag = str(headers.get('ETag') or '').strip()
    if etag and not etag.startswith('W/'):
        return etag
    return str(headers.get('Last-Modified') or '').strip()


def conditional(tag):
    """True when ``tag`` can be sent as ``If-Range``: a quoted entity tag, or a date.

    Mail Cloud names a file by a bare hash — ``ETag: 3f2a…`` without quotes. Sent back
    as ``If-Range``, a server that follows the grammar reads a value without a closing quote as a date, finds it wrong
    and answers with the whole file: a download paused at 200 MB started again from its first byte. Such a tag is not
    sent; it is compared here with the one the partial answer carries."""
    tag = str(tag or '')
    return (len(tag) >= 2 and tag.startswith('"') and tag.endswith('"')) or tag.endswith(' GMT')


def rest(open_request, url, request_headers, offset, total, tag, why=None):
    """The answer that continues this very file at ``offset``, or None; ``why`` receives the reason of a refusal."""
    def refused(reason):
        if why is not None:
            why.append(reason)

    headers = dict(request_headers)
    headers['Range'] = f'bytes={offset}-'
    if tag and conditional(tag):
        headers['If-Range'] = tag
    try:
        response = open_request(urllib.request.Request(url, headers=headers))
    except (OSError, http.client.HTTPException) as exc:
        refused(f'HTTP {exc.code}' if isinstance(getattr(exc, 'code', None), int) else type(exc).__name__)
        return None
    try:
        code = int(response.getcode() or 0)
        start, whole, said = _range_of(response, total)
        answered = validator(response.headers)
        if code != 206:
            refused(f'HTTP {code} sans plage')
        elif start != offset or whole != total:
            refused(f'autre longueur ou autre début ({said})')
        elif tag and not conditional(tag) and answered and answered != tag:
            refused('autre version du fichier')
        else:
            return response
    except (TypeError, ValueError):
        refused('réponse illisible')
    response.close()
    return None


STEP = 256 * 1024


def chunks(response, total, reopen, wait, size=1024 * 1024, limit=RESUMES, start=0):
    """Yield the body of ``response``; ``reopen(offset, count)`` gives the rest of the same file, or None.
    ``start`` is what the file already holds when ``response`` is itself the rest of it.

    A connection that gave nothing since the previous one is not asked again: a server that accepts the range and
    then sends no byte would otherwise be called twenty times."""
    done, count = start, 0
    opened = None
    try:
        while True:
            gained, broken = 0, None
            # read(1 Mio) waits for the whole mebibyte: 13 s on a host held to 80 Ko/s, and pause, progress and room
            # are only looked at between two blocks. read1 gives what one network read brought, 256 Kio at most.
            read = (lambda r=response: r.read1(min(size, STEP))) if isinstance(response, (http.client.HTTPResponse, io.BufferedIOBase)) else (lambda r=response: r.read(size))
            try:
                for chunk in iter(read, b''):
                    done += len(chunk)
                    gained += len(chunk)
                    yield chunk
            except (OSError, http.client.HTTPException) as exc:
                broken = exc
            if total and done >= total:
                return
            following = None
            if total and gained and count < limit:
                wait(WAITS[min(count, len(WAITS) - 1)])  # Raises when the transfer is cancelled meanwhile.
                following = reopen(done, count + 1)
            if following is None:
                if broken:
                    raise broken
                return  # The caller compares what it wrote with the announced length.
            if opened is not None:
                opened.close()
            response = opened = following
            count += 1
    finally:
        if opened is not None:
            opened.close()
