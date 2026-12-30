"""Read only the target's GET context; never accept server aria2 arguments or commands."""
import datetime
import math
import time
import urllib.parse
from .gsh_resolution_guard import ResolutionError
from ..core.i18n import tr


def expiry(value):
    if value in (None, ''):return 0
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if not math.isfinite(value):raise ValueError('non-finite expiry')
            return float(value)
        return datetime.datetime.fromisoformat(str(value).replace('Z', '+00:00')).timestamp()
    except (ValueError, OverflowError, TypeError):
        raise ResolutionError(tr('Expiration de lien invalide ; relancer la résolution.', 'Invalid link expiry; start the resolution again.'), 'link_expired', authoritative=True) from None


def cookie_header(rows, url):
    host = urllib.parse.urlsplit(url).hostname or ''
    path = urllib.parse.urlsplit(url).path or '/'
    result = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):continue
        domain = str(row.get('domain') or '').lstrip('.').lower()
        if not domain or not (host == domain or not row.get('hostOnly') and host.endswith('.' + domain)):continue
        wanted = str(row.get('path') or '/')
        if path != wanted and not path.startswith(wanted.rstrip('/') + '/'):continue
        end = row.get('expires', row.get('expirationDate'))
        if end not in (None, '', -1) and expiry(end) <= time.time():continue
        name, value = str(row.get('name') or ''), str(row.get('value') or '')
        if not name or any(ord(c) < 32 or ord(c) == 127 for c in name + value) or any(c in name for c in ';= '):continue
        result.append(name + '=' + value)
    return '; '.join(result)[:8192]


def context(target, doc):
    request = target.get('download_request') if isinstance(target.get('download_request'), dict) else {}
    aria = target.get('aria2c') if isinstance(target.get('aria2c'), dict) else {}
    top = doc.get('download_request') if isinstance(doc.get('download_request'), dict) else {}
    if str(request.get('method') or top.get('method') or 'GET').upper() != 'GET':
        raise ResolutionError(tr('Méthode de téléchargement autre que GET refusée.', 'Download method other than GET refused.'), 'invalid_context', authoritative=True)
    headers = {}
    for line in aria.get('headers') or []:
        if isinstance(line, str) and ':' in line:
            key, value = line.split(':', 1);headers[key.strip()] = value.strip()
    end = expiry(target.get('expires_at') or request.get('expires_at') or doc.get('expires_at') or top.get('expires_at'))
    if end and end <= time.time() + 5:
        raise ResolutionError(tr('Lien expiré ou trop proche de son expiration ; relancer la résolution.', 'Link expired or too close to its expiry; start the resolution again.'), 'link_expired', True, authoritative=True)
    return request, aria, top, headers, end
