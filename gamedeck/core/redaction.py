from __future__ import annotations
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

_SECRET_QUERY_KEYS={
    'token','access_token','refresh_token','authkey','api_key','apikey','passkey',
    'password','passwd','secret','signature','sig','cookie','session','session_id','sid',
}


def _redact_url(match):
    raw=match.group(0)
    try:
        p=urlsplit(raw)
        if p.scheme not in {'http','https'} or not p.hostname:
            return raw
        host=p.hostname
        if ':' in host and not host.startswith('['): host=f'[{host}]'
        if p.port is not None: host=f'{host}:{p.port}'
        pairs=[]
        for k,v in parse_qsl(p.query,keep_blank_values=True):
            pairs.append((k,'********' if k.casefold() in _SECRET_QUERY_KEYS else v))
        return urlunsplit((p.scheme,host,p.path,urlencode(pairs,doseq=True),p.fragment))
    except Exception:
        return '[REDACTED_URL]'


def redact_text(value):
    text=str(value or '')
    if not text:
        return text
    text=re.sub(r'(?i)\bBearer\s+[^\s,;]+','Bearer ********',text)
    text=re.sub(r'https?://[^\s<>"\']+',_redact_url,text)
    text=re.sub(r'(?i)\b(cookie|set-cookie)\s*:\s*[^\r\n]+',r'\1: ********',text)
    text=re.sub(r'(?i)\b(token|access_token|refresh_token|authkey|api_key|apikey|passkey|password|passwd|secret|signature|sig|session_id|sid)\s*=\s*[^\s&;,]+',r'\1=********',text)
    text=re.sub(r'(?i)magnet:\?[^\s]+','magnet:[REDACTED]',text)
    text=re.sub(r'(?<![A-Za-z0-9_])/home/[^/\s]+','/home/<user>',text)
    return text


def redact_value(value):
    """Recursively redact secrets in diagnostic/persistent user-visible values."""
    if isinstance(value, dict):
        out={}
        for k,v in value.items():
            key=str(k)
            folded=key.casefold().replace('-', '_')
            sensitive=(folded in _SECRET_QUERY_KEYS or any(x in folded for x in ('password','passwd','passkey','secret','token','authkey','api_key','apikey','cookie','authorization','credential','session_id','private_key')))
            out[k]='********' if sensitive and v not in (None,'',False,0) else redact_value(v)
        return out
    if isinstance(value, list):
        return [redact_value(v) for v in value]
    if isinstance(value, tuple):
        return tuple(redact_value(v) for v in value)
    if isinstance(value, str):
        return redact_text(value)
    return value
