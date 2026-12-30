"""Bounded GSH correlation facts. Never retain URLs, bodies or request headers."""
import contextlib
import contextvars
import functools
import inspect
import re
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from .. import __version__
from .gsh_api_dialog import dialog_id, subject_of

_OP = contextvars.ContextVar('gsh_operation', default=None)
_LOCK = threading.Lock()
_ROWS = deque(maxlen=64)
_CODES = frozenset('validation_error authentication_required access_denied selection_conflict '
    'catalog_revision_mismatch release_game_mismatch release_source_mismatch source_identity_conflict '
    'release_client_domain_mismatch execution_context_mismatch index_preparing rate_limited '
    'upstream_timeout not_found not_ready interactive_required client_resolution_required '
    'incomplete_listing internal_error'.split())


@contextlib.contextmanager
def operation_scope(subject=None):
    if _OP.get() is not None:
        yield
        return
    token = _OP.set({'id': str(uuid.uuid4()), 'attempt': 0, 'dialog': dialog_id(subject)})
    try:yield
    finally:_OP.reset(token)


def operation(fn):
    if inspect.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def wrapped(*args, **kwargs):
            with operation_scope(subject_of(fn, args, kwargs)):return await fn(*args, **kwargs)
    else:
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            with operation_scope(subject_of(fn, args, kwargs)):return fn(*args, **kwargs)
    return wrapped


def response_facts(headers):
    """Project only typed diagnostic headers; unknown remote strings are dropped."""
    if not headers or headers.get('X-GSH-Diagnostics') != '1':return {}
    out = {}
    trace = headers.get('X-GSH-Trace-Id', '')
    if isinstance(trace, str) and re.fullmatch(r'[0-9a-f]{32}', trace):out['traceId'] = trace
    version = headers.get('X-GSH-Server-Version', '')
    if isinstance(version, str) and re.fullmatch(r'\d{1,5}\.\d{1,5}\.\d{1,5}(?:-(?:alpha|beta|rc)\.?\d{1,6})?', version):out['serverVersion'] = version
    code = headers.get('X-GSH-Error-Code')
    if isinstance(code, str) and code in _CODES:out['errorCode'] = code
    retry = headers.get('X-GSH-Retryable')
    if retry in ('true', 'false'):out['retryable'] = retry == 'true'
    for header, key, bound in [('X-GSH-Response-Ms','serverResponseMs',3600000), ('Retry-After','retryAfterSeconds',86400)]:
        raw = headers.get(header, '')
        if isinstance(raw, str) and re.fullmatch(r'\d{1,8}(?:\.\d{1,4})?', raw):
            out[key] = min(float(raw), bound)
        elif key == 'retryAfterSeconds' and isinstance(raw, str) and 20 <= len(raw) <= 40:  # HTTP-date form
            try:out[key] = float(min(bound, max(0, round((parsedate_to_datetime(raw) - datetime.now(timezone.utc)).total_seconds()))))
            except (TypeError, ValueError):pass
    return out


_CURL_HEADERS = ('X-GSH-Diagnostics','X-GSH-Trace-Id','X-GSH-Server-Version','X-GSH-Error-Code','X-GSH-Retryable','X-GSH-Response-Ms','Retry-After')
# curl >= 7.84 expands %header{}; an older curl leaves the text, which response_facts rejects.
CURL_HEADER_FORMAT = ''.join('\t%header{' + name + '}' for name in _CURL_HEADERS)


def curl_response_facts(fields):
    """Typed facts from the curl fallback's --write-out fields (same validation as urllib)."""
    return response_facts({name:value.strip() for name, value in zip(_CURL_HEADERS, fields or ()) if value.strip()})


def route_template(url):
    path = urlsplit(url).path
    # No dynamic identifier, query, mount prefix or origin enters the ring.
    hit = re.search(r'/api/(?:media/)?(discovery|store-downloads|download-resolver)(/.*)?$', path)
    if not hit:return '/api/{other}'
    family, tail = hit.group(1), hit.group(2) or ''
    leaf = tail.strip('/').split('/')[0]
    allowed = {'capabilities','resolve','home','games','facets','metadata','collections','releases','human-challenge'}
    leaf = leaf if leaf in allowed else '{other}'
    return '/api/' + family + '/' + leaf + ('/{id}' if '/' in tail.strip('/') else '')


def _utc():return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


class Attempt:
    def __init__(self, url, phase, method='GET'):
        state = _OP.get()
        with _LOCK:
            state['attempt'] += 1
            number = state['attempt']
        self.row = {'operationId':state['id'], 'attempt':number,
                    'phase':phase if phase in {'resolver','capabilities','discovery','release'} else 'request',
                    'method':'POST' if method == 'POST' else 'GET', 'route':route_template(url),
                    'startedAt':_utc(), 'traceUnavailable':True}
        if state.get('dialog'):self.row['dialogId'] = state['dialog']
        self.started = time.monotonic()

    def headers(self, headers):
        return {**(headers or {}), 'X-GSH-Client':'gamedeck', 'X-GSH-Client-Version':__version__,
                'X-GSH-Operation-Id':self.row['operationId']}

    def response(self, headers=None, *, status=None, facts=None):
        self.row.update(response_facts(headers) if facts is None else facts)
        if type(status) is int and 100 <= status <= 599:self.row['httpStatus'] = status
        self.row['traceUnavailable'] = not bool(self.row.get('traceId'))

    def business(self, doc):
        if not isinstance(doc,dict):return
        code=doc.get('code')
        if isinstance(code,str) and code in _CODES:self.row['businessCode']=code
        for key in ('download_ready','retryable','refreshRequired'):
            if isinstance(doc.get(key),bool):self.row[key]=doc[key]

    def error(self, error):
        seen = set()
        for _ in range(6):
            if error is None or id(error) in seen:break
            seen.add(id(error))
            if getattr(error,'headers',None) is not None:
                self.response(error.headers, status=getattr(error,'code',None))
                break
            if isinstance(getattr(error,'gsh_diagnostic',None),dict):  # curl fallback
                self.response(status=getattr(error,'code',None), facts=error.gsh_diagnostic)
                break
            error = error.__cause__ or error.__context__

    def finish(self):
        self.row.update(endedAt=_utc(), durationMs=round((time.monotonic()-self.started)*1000,2))
        with _LOCK:_ROWS.append(dict(self.row))


@operation
def traced_fetch(fetch, url, *, phase, **kwargs):
    attempt = Attempt(url, phase, kwargs.get('method','GET'))
    kwargs['headers'] = attempt.headers(kwargs.get('headers'))
    try:
        result, meta = fetch(url, **kwargs)
        # Metadata here is projected by the transport, never the response body.
        attempt.response(status=(meta or {}).get('status'), facts=(meta or {}).get('gsh_diagnostic') or {})
        attempt.business(result)
        return result, meta
    except Exception as exc:
        attempt.error(exc)
        attempt.row['failureType'] = 'http' if attempt.row.get('httpStatus') else 'local_or_network'
        raise
    finally:attempt.finish()


def snapshot():
    with _LOCK:return {'limit':64, 'attempts':[dict(row) for row in _ROWS]}
