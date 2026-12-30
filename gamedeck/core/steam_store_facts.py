"""What a game's sheet says beside the Catalogue's own words, from Steam's store page (appdetails): its price, the press,
the controller, the age rating, its screenshots and the systems Steam sells it for — a release « for Linux » of a game Steam
sells for Windows only is the Windows game packaged with Wine, never a Linux port. Text only; never an installation record."""
import re


def store_facts(data):
    out={}
    platforms=data.get('platforms')
    if isinstance(platforms,dict):
        out['steam_platforms']={key:platforms.get(key) is True for key in ('windows','mac','linux')}
    if data.get('is_free') is True:out['steam_price']={'free':True}
    else:
        price=data.get('price_overview')
        if isinstance(price,dict):
            try:
                currency=str(price.get('currency') or '')
                final,initial,discount=int(price.get('final')),int(price.get('initial') or price.get('final')),int(price.get('discount_percent') or 0)
                if re.fullmatch(r'[A-Z]{3}',currency) and 0<=final<=10**7 and 0<=initial<=10**7 and 0<=discount<=100:
                    out['steam_price']={'currency':currency,'final':final,'initial':initial,'discount':discount}
            except (TypeError,ValueError):pass
    metacritic=data.get('metacritic')
    if isinstance(metacritic,dict) and isinstance(metacritic.get('score'),int) and 0<metacritic['score']<=100:out['steam_metacritic']=metacritic['score']
    pad=str(data.get('controller_support') or '').lower()
    if pad in ('full','partial'):out['steam_controller']=pad
    ratings=data.get('ratings') if isinstance(data.get('ratings'),dict) else {}
    for board in ('pegi','usk','esrb'):
        row=ratings.get(board)
        value=str(row.get('rating') or '').strip()[:8] if isinstance(row,dict) else ''
        if re.fullmatch(r'[0-9]{1,2}|[A-Za-z]{1,4}',value):out['steam_age']={'board':board,'value':value.upper()};break
    shots=[]
    for row in data.get('screenshots') if isinstance(data.get('screenshots'),list) else []:
        url=str(row.get('path_thumbnail') or '') if isinstance(row,dict) else ''
        if url.startswith('https://') and len(url)<400:shots.append(url)
        if len(shots)==8:break
    if shots:out['steam_screenshots']=shots
    from .steam_storage_estimate import storage
    if storage(data):out['steam_storage']=storage(data)   # the room it needs: a tile's estimate when no release says a size
    return out
