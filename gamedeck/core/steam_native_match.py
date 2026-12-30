import heapq
from collections import Counter
from difflib import SequenceMatcher
from .adult_content import adult_content; from .title_year import as_known
from .title_apart import letters_apart, more_than_an_edition, sequel_apart as _sequel_apart


def build_match_index(rows):
    from .catalog_title_index import compared  # the one definition of what the search compares of a game
    index=[]
    for i,g in enumerate(rows):
        titles=compared(g)
        if titles:index.append((i,g,titles[0],Counter(titles[0]),[(a,Counter(a)) for a in titles[1:]]))
    return index


_COMMON={ch:i for i,ch in enumerate(' etaoinsrhldcumfpgwybvkxjqz')}   # The needle's rarest letters first


def _bound(nc,nlen,s,c,floor=-1.0):
    """Upper bound of s's likeness: length, then shared letters, rarest first, stopped once under ``floor`` (c None: s counts)."""
    tot=nlen+len(s);lb=2.0*min(nlen,len(s))/tot if tot else 0.0
    if lb<=floor or not tot:return lb
    inter=0;left=nlen;need=floor*tot/2.0;get=s.count if c is None else c.get
    for ch,n in (nc if isinstance(nc,list) else nc.items()):
        m=get(ch);left-=n;inter+=(n if n<m else m) if m else 0
        if inter+left<=need:return 2.0*(inter+left)/tot
    return 2.0*inter/tot


def match_catalog(rows,title='',store_appid=0,limit=5,index=None,strict=False):
    try:aid=int(store_appid or 0)
    except Exception:aid=0
    if aid:
        exact=[]
        for g in rows:
            try:gid=int(g.get('store_appid') or 0)
            except (TypeError,ValueError):gid=0
            if gid==aid:exact.append(g)
        if exact:return {'matched':True,'score':1.0,'method':'store_appid','game':exact[0],'suggestions':exact[:1]}
    from .catalog_title_index import compared_form
    needle=compared_form(title)
    if not needle:return {'matched':False,'score':0.0,'method':'none','game':None,'suggestions':[]}
    if index is None:index=build_match_index(rows)
    top=rank(index,needle,max(1,int(limit or 5)),strict)
    if not top:return {'matched':False,'score':0.0,'method':'none','game':None,'suggestions':[]}
    suggestions=[suggestion(rows[i],s) for s,_,i in top]
    score,g=top[0][0],rows[top[0][2]]
    return {'matched':score>=0.84,'recommended':score>=0.92,'score':round(float(score),3),'method':'title','game':g if score>=0.84 else None,'suggestions':suggestions}


def _holds(needle,nlen,hay,strict):
    """Whether one of two titles holds the other, which makes them 0.94 alike.

    What is typed in a search may stop inside a word of a title (« witch » finds « The Witcher »). A title is held
    by what is searched only as whole words and from five letters: « Izon » is not in « Forza Horizon », nor « Ou »
    in « Counter-Strike 2 » — both were answered at 0.94.
    ``strict`` — an adoption, where 0.94 means « this is that game »: the shorter must begin the longer, as whole
    words, and what follows must be an edition and not begin with a number. « Battle.net » is not « Mega Man Battle
    Network », nor « Warcraft II: Battle.net Edition »; « Portal 2 » is not « Portal », nor « Stray » « Stray Gods ».
    """
    if nlen<5:
        # « halo » is held by « Halo Infinite » as a whole word — it only had the letters'
        # likeness (0.47), under « Dahalo » (0.80); never inside a word, never for an adoption, never under three letters
        return not strict and nlen>=3 and needle.isalpha() and f' {needle} ' in f' {hay} '
    if strict:return (hay.startswith(needle+' ') or (len(hay)>=5 and needle.startswith(hay+' '))) and not _sequel_apart(needle,hay) and not more_than_an_edition(needle,hay)
    return needle in hay or (len(hay)>=5 and f' {hay} ' in f' {needle} ')


def rank(index,needle,k,strict=False,start=(),above=-1.0):
    """The k best entries of a match index for a title as compared, best first: (score, -position, position). An adoption (``strict``) only asks whether one of them is that game: a title that cannot reach 0.84 is not compared letter by letter (1 to 2 s for a shortcut the catalogue does not have, on 16 000 games).
    ``start``: ``rank`` of some entries — the others are compared above its k-th only, most by length: same answer, sooner. ``above``: no score at or under it is wanted."""
    nc=sorted(Counter(needle).items(),key=lambda x:-_COMMON.get(x[0],99));nlen=len(needle);sm=SequenceMatcher(None);sm.set_seq1(needle);base=max(0.8399 if strict else -1.0,above)
    def ratio(s):sm.set_seq2(s);return sm.ratio()
    heap=list(start)[:k];heapq.heapify(heap);done={i for _s,_m,i in heap}
    for i,g,hay,hc,alts in index:
        if i in done:continue
        primary=1.0 if hay==needle else 0.94 if _holds(needle,nlen,hay,strict) else None
        full=len(heap)>=k;floor=max(base,heap[0][0]) if full else base;ub_p=primary if primary is not None else (lb if (lb:=2.0*min(nlen,len(hay))/(nlen+len(hay)))<=floor else _bound(nc,nlen,hay,hc,floor));ubs=[lb if (lb:=2.0*min(nlen,len(a))/(nlen+len(a)))<=floor else _bound(nc,nlen,a,ac,floor) for a,ac in alts];ub=max([ub_p,*ubs])  # Most alts by their length alone
        # At the k-th's score, the first in the index wins, in whatever order the entries come (``start``)
        if ub<floor or (ub==floor and not (full and heap[0][0]==floor and -i>heap[0][1])):continue
        score=primary if primary is not None else ratio(hay)
        if strict and primary is None and score>0.80 and letters_apart(needle,hay):score=0.80  # alike, and another game
        for (a,_),u in zip(alts,ubs):
            if u>score:
                alike=ratio(a);score=max(score,0.80 if strict and alike>0.80 and letters_apart(needle,a) else alike)
        item=(score,-i,i)
        if len(heap)<k:heapq.heappush(heap,item)
        elif item>heap[0]:heapq.heapreplace(heap,item)
    return sorted(heap,key=lambda x:(-x[0],x[2]))


def suggestion(g,s):
    """What the search answers of a game it found, with its score."""
    g=as_known(g);art=g.get('artwork') if isinstance(g.get('artwork'),dict) else {}
    images={k:art[k] for k in ('cover','header','hero','icon','igdb_cover') if art.get(k)}
    meta=g.get('artwork_meta') if isinstance(g.get('artwork_meta'),dict) else {}
    evidence={k:{p:v for p,v in value.items() if p in {'url','role','role_quality','manual','width','height','provider'}} for k,value in meta.items() if k in images and isinstance(value,dict)}
    from .search_relevance import known_game;manual=[k for k in g.get('artwork_manual') or [] if k in images] if isinstance(g.get('artwork_manual'),list) else []
    return {'id':g.get('id'),'title':g.get('title'),'score':round(float(s),3),'store_appid':g.get('store_appid'),'steam_appid':g.get('steam_appid'),'installed':bool(g.get('installed')),'source_count':len(g.get('sources') or []),'sources':g.get('sources') or [],'artwork':images,'artwork_meta':evidence,'artwork_manual':manual[:5],'identity_unreliable':bool(g.get('identity_unreliable')),'notoriety':known_game(g),**({'adult':True} if adult_content(g) else {}),**({'other_game':True} if g.get('other_game') else {})}   # Adult content by its data (core/adult_content)
