"""Bounded, text-only Steam Store presentation; never an installation record."""
import re
import html
from .steam_store_facts import store_facts as _store_facts
from .steam_store_items import item_facts as _item_facts
try:
    from html.parser import HTMLParser
except ImportError:  # Decky's frozen Python omits this optional stdlib submodule.
    HTMLParser=None

LANGUAGES=frozenset(('english','french','german','italian','spanish','latam','portuguese','brazilian','russian','ukrainian','polish','czech','hungarian','romanian','bulgarian','greek','turkish','arabic','thai','vietnamese','indonesian','finnish','swedish','norwegian','danish','dutch','japanese','koreana','schinese','tchinese'))
def steam_language(value):
    value=str(value or '').strip().lower()
    return value if value in LANGUAGES else 'english'

class _Text(HTMLParser or object):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.hidden+=1
        elif tag in ('br','p','div','li','h1','h2','h3','ul'):self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.hidden=max(0,self.hidden-1)
        elif tag in ('p','div','li','h1','h2','h3','ul'):self.parts.append('\n')
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)
def _fallback(value):
    value=re.sub(r'(?is)<(script|style)\b[^<>]*>.*?(?:</\1\s*>|$)','',value)
    value=re.sub(r'(?s)<!--.*?(?:-->|$)','',value)
    value=re.sub(r'(?i)</?(?:br|p|div|li|h[1-6]|ul)\b[^<>]*>','\n',value)
    return html.unescape(re.sub(r'<[^<>]*>','',value))
def plain(value,limit=20000):
    raw=str(value or '')[:200000]
    if HTMLParser is None:
        return '\n\n'.join(line for line in (re.sub(r'\s+',' ',part).strip() for part in _fallback(raw).split('\n')) if line)[:limit]
    parser=_Text()
    try:parser.feed(raw)
    except Exception:return ''
    return '\n\n'.join(line for line in (re.sub(r'\s+',' ',part).strip() for part in ''.join(parser.parts).split('\n')) if line)[:limit]
def project(document,aid,language):
    row=document.get(str(aid)) if isinstance(document,dict) else None
    data=row.get('data') if isinstance(row,dict) and row.get('success') is True else None
    if not isinstance(data,dict):return None
    if 'steam_appid' in data and str(data['steam_appid'])!=str(aid):return None
    description=plain(data.get('about_the_game') or data.get('detailed_description') or data.get('short_description'))
    words=lambda rows:[plain(value,160) for value in (rows if isinstance(rows,list) else []) if isinstance(value,str)][:20]
    genres=[plain(row.get('description'),100) for row in (data.get('genres') if isinstance(data.get('genres'),list) else []) if isinstance(row,dict) and row.get('description')][:20]
    supported=str(data.get('supported_languages') or '').split('<br')[0]
    # the languages with full audio: Steam marks them with a star in the same list
    voiced=[part.replace('*','').strip() for part in plain(supported,1200).split(',') if '*' in part][:40]
    languages=[part.strip() for part in plain(supported,1200).replace('*','').split(',') if part.strip()][:40]
    categories=data.get('categories') if isinstance(data.get('categories'),list) else []
    return {'ok':True,'app_id':aid,'language':language,'presentation':{
        'description':description,'genres':genres,'developers':words(data.get('developers')),'publishers':words(data.get('publishers')),
        'release_date':plain((data.get('release_date') or {}).get('date'),100) if isinstance(data.get('release_date'),dict) else '',
        'steam_supported_languages':languages,'steam_workshop':any(isinstance(row,dict) and str(row.get('id'))=='30' for row in categories),
        # Steam's own « Shared/Split Screen » categories (24, 37 PvP, 39 co-op) — a local mode the source may not tell
        'steam_split_screen':any(isinstance(row,dict) and str(row.get('id')) in ('24','37','39') for row in categories),
        'steam_languages_audio':voiced,
        # Steam's short description, the one the store's sheets show (the rule of facts), in the language asked
        'short_description':plain(data.get('short_description'),1200),
        **_store_facts(data),
        **_item_facts(document.get('_items'),aid),
    },'localized_keys':['description','genres','release_date','short_description'],'description_matches_english':None}
