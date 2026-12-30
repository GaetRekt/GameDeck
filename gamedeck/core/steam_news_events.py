"""Project Valve's localized publisher events, without returning unrelated event fields."""
import re
import urllib.parse
from .runtime_metrics import count, span
from .steam_news_text import article_text
from .i18n import tr

LANGUAGES=('english','german','french','italian','koreana','spanish','schinese','tchinese','russian','thai','japanese','portuguese','polish','danish','dutch','finnish','norwegian','swedish','hungarian','czech','romanian','turkish','brazilian','bulgarian','greek','arabic','ukrainian','latam','vietnamese','sc_schinese','indonesian')
def news_language(value):
    value=str(value or '').strip().lower()
    return value if value in LANGUAGES else 'english'
def localized_events(aid,number,maxlength,language,fetch,clean):
    params=urllib.parse.urlencode({'appid':aid,'offset':0,'count':number,'l':language})
    count('steam_news.http')
    with span('steam_news.fetch'):
        doc,_=fetch('https://store.steampowered.com/events/ajaxgetpartnereventspageable/?'+params,
                    headers={'User-Agent':'GameDeck/2.2','Accept':'application/json'},timeout=4,max_bytes=2*1024*1024)
    if not isinstance(doc,dict) or doc.get('success') not in (1,True) or not isinstance(doc.get('events',[]),list):
        raise ValueError(tr('Réponse des annonces Steam invalide', 'Invalid Steam announcements answer'))
    rows=[]
    # Valve omits events on a successful feed with no announcements (e.g. CoD2).
    for event in doc.get('events',[])[:30]:
        if not isinstance(event,dict) or str(event.get('appid'))!=str(aid) or event.get('hidden') or event.get('published') is False:continue
        body=event.get('announcement_body')
        if not isinstance(body,dict) or body.get('hidden'):continue
        code=body.get('language')
        try:code=-1 if isinstance(code,bool) else int(code)
        except (TypeError,ValueError,OverflowError):code=-1
        actual=LANGUAGES[code] if 0<=code<len(LANGUAGES) else ''
        # Steam's requested language, with its explicit English fallback only.
        if actual not in (language,'english'):continue
        gid=str(event.get('gid') or '')
        if not re.fullmatch(r'[1-9][0-9]{0,21}',gid):continue
        try:date=max(0,int(body.get('posttime') or event.get('rtime32_start_time') or 0))
        except (TypeError,ValueError,OverflowError):date=0
        title=clean(body.get('headline') or event.get('event_name'),220)
        if not title:continue
        rows.append({'id':gid,'title':title,'blurb':clean(body.get('body'),maxlength),
                     'url':f'https://store.steampowered.com/news/app/{aid}/view/{gid}?'+urllib.parse.urlencode({'l':language}),
                     'date':date,'feed':tr('Annonces Steam', 'Steam announcements'),'author':'','official':True,
                     'language':actual,'requested_language':language,'language_fallback':actual!=language,**article_text(body.get('body'))})
    return {'ok':True,'app_id':aid,'language':language,'items':rows[:number],'source':'steam-publisher-events'}
