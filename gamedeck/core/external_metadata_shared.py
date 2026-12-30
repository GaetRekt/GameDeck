"""Shared constants/helpers for external metadata providers."""
import json
import re

IGDB_TOKEN_URL = 'https://id.twitch.tv/oauth2/token'
IGDB_GAMES_URL = 'https://api.igdb.com/v4/games'
IGDB_IMG = 'https://images.igdb.com/igdb/image/upload/{size}/{image_id}.jpg'
PCGW_API = 'https://www.pcgamingwiki.com/w/api.php'
MIN_SCORE = 0.92
STEAM_APPID_SCORE = 0.97
CACHE_TTL = 30 * 24 * 3600
EMPTY_TTL = 7 * 24 * 3600

def _clean_list(value):
    out=[]
    for x in value if isinstance(value,list) else re.split(r'[,;]',str(value or '')):
        x=re.sub(r'^(Company|Genre|Series):','',str(x or '')).strip()
        if x and x not in out:out.append(x[:120])
    return out[:12]

def _esc(value):
    return str(value or '').replace('\\',' ').replace('"',' ').replace("'",' ').strip()[:200]

def _cache_title(value):
    return re.sub(r'\s+',' ',str(value or '').strip()).casefold()[:240]

def _http_error_message(exc,prefix='API'):
    code=getattr(exc,'code',None);detail=''
    try:
        raw=exc.read(4096) if hasattr(exc,'read') else b''
        text=raw.decode('utf-8','replace').strip() if raw else ''
        if text:
            try:
                doc=json.loads(text)
                if isinstance(doc,dict):detail=str(doc.get('message') or doc.get('error') or doc.get('status') or '')
                elif isinstance(doc,list) and doc and isinstance(doc[0],dict):detail=str(doc[0].get('message') or doc[0].get('error') or '')
            except Exception:detail=' '.join(text.split())[:280]
    except Exception:detail=''
    base=f'{prefix} HTTP {code}' if code else f'{prefix}: {exc}'
    return f'{base} · {detail[:280]}' if detail else base
