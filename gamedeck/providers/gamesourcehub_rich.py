"""Compact projection of rich GameSourceHub 0.1.171+ game metadata.

The upstream catalogue can repeat the same IGDB/game-level payload on several
releases.  Keep it while providers are being merged, aggregate it once per game,
then drop the transient ``_gsh_rich`` source copy before catalog.json is saved.
"""
from __future__ import annotations

from .gamesourcehub_transport import _safe_dict, _safe_list, _text


def _texts(value, limit=32, item_limit=128):
    out=[];seen=set()
    for raw in _safe_list(value):
        text=_text(raw,item_limit)
        key=text.casefold()
        if text and key not in seen:
            seen.add(key);out.append(text)
        if len(out)>=limit:break
    return out


def _https_list(value, limit=12):
    out=[]
    for raw in _safe_list(value):
        url=str(raw or '').strip()
        if url.startswith('https://') and url not in out:out.append(url)
        if len(out)>=limit:break
    return out


def _language_supports(value):
    """Collapse Interface/Audio/Subtitles rows into one compact row per locale."""
    rows={};order=[]
    for raw in _safe_list(value):
        if not isinstance(raw,dict):continue
        name=_text(raw.get('language'),64);locale=_text(raw.get('locale'),24);kind=_text(raw.get('support_type'),24)
        if not (name or locale):continue
        key=(locale.casefold() or name.casefold())
        if key not in rows:
            rows[key]={'language':name,'locale':locale,'support':[]};order.append(key)
        if kind and kind not in rows[key]['support']:rows[key]['support'].append(kind)
        if len(order)>=48:break
    return [rows[k] for k in order]


def _websites(value):
    out=[];seen=set()
    for raw in _safe_list(value):
        if not isinstance(raw,dict):continue
        url=str(raw.get('url') or '').strip()
        if not url.startswith('https://') or url in seen:continue
        seen.add(url);out.append({'url':url[:2048],'type':_text(raw.get('type'),48),'trusted':bool(raw.get('trusted'))})
        if len(out)>=16:break
    return out


def _videos(value):
    out=[];seen=set()
    for raw in _safe_list(value):
        if not isinstance(raw,dict):continue
        vid=_text(raw.get('video_id'),64)
        if not vid or vid in seen:continue
        seen.add(vid);out.append({'video_id':vid,'name':_text(raw.get('name'),128)})
        if len(out)>=12:break
    return out


_MP_FLAGS=('campaigncoop','dropin','lancoop','offlinecoop','onlinecoop','splitscreen','splitscreenonline')
_MP_MAX=('offlinecoopmax','offlinemax','onlinecoopmax','onlinemax')


def _mp_fields(raw, out):
    for key in _MP_FLAGS:
        if isinstance(raw.get(key),bool):out[key]=raw[key]
    for key in _MP_MAX:
        try:
            n=int(raw.get(key) or 0)
            if n>0:out[key]=min(n,128)
        except (TypeError,ValueError):pass
    return out


def _multiplayer(value):
    out=_mp_fields(_safe_dict(value),{});platforms=[]
    for row in _safe_list(value.get('platforms') if isinstance(value,dict) else None):
        if isinstance(row,dict) and _text(row.get('platform'),64):platforms.append(_mp_fields(row,{'platform':_text(row.get('platform'),64)}))
        if len(platforms)>=8:break
    if platforms:out['platforms']=platforms
    return out


def _protondb(value):
    raw=_safe_dict(value);out={}
    for key in ('tier','confidence','trendingTier','bestReportedTier'):
        text=_text(raw.get(key),32)
        if text:out[key]=text
    for key in ('score','total'):
        value=raw.get(key)
        if isinstance(value,(int,float)) and not isinstance(value,bool):out[key]=value
    return out


_RELEASE_KEYS=('coop_slots','multi_slots','steam_build_posted','steam_build_latest')


def _sig(value):
    return (len(value),str(value[0])[:96],str(value[len(value)//2])[:96],str(value[-1])[:96]) if isinstance(value,list) and value else value if isinstance(value,(str,int,float)) else None


def _game_rich(pick):
    out={
        'display_title':_text(pick('display_title'),512),
        'language_supports':_language_supports(pick('language_supports')),
        'artworks':_https_list(pick('artworks'),12),
        'websites':_websites(pick('websites')),
        'videos':_videos(pick('videos')),
        'game_modes':_texts(pick('game_modes'),12), 'themes':_texts(pick('themes'),16),
        'franchises':_texts(pick('franchises'),16), 'collections':_texts(pick('collections'),16),
        'player_perspectives':_texts(pick('player_perspectives'),12), 'alternative_names':_texts(pick('alternative_names'),32,192),
        'multiplayer_details':_multiplayer(pick('multiplayer_details')),
        'game_type':_text(pick('game_type'),64), 'game_status':_text(pick('game_status'),64),
        'igdb_url':_text(pick('igdb_url'),2048), 'parent_game_id':_text(pick('parent_game_id'),64),
        'protondb':_protondb(pick('protondb')),
    }
    for key in ('rating','rating_count','aggregated_rating','aggregated_rating_count','total_rating','total_rating_count'):
        value=pick(key)
        if isinstance(value,(int,float)) and not isinstance(value,bool):out[key]=value
    return {k:v for k,v in out.items() if v not in ('',[],{},None)}


def rich_metadata(item, extra, memo=None):
    """Return bounded, JSON-safe rich metadata useful to GameDeck's game page.

    GameSourceHub repeats the same IGDB payload on every release of a game.
    With ``memo`` (one dict per normalisation run) the game-level part is built once
    and shared, read-only, by those releases: ~60 % less row memory on rich catalogues.
    """
    pick=lambda key:item.get(key) if item.get(key) not in (None,'',[],{}) else extra.get(key)
    key=None
    if memo is not None:
        gid=_text(item.get('canonical_game_id') or _safe_dict(extra.get('identity')).get('canonical_game_id'),256)
        if gid:key=(gid,*(_sig(pick(k)) for k in ('igdb_url','display_title','language_supports','alternative_names','artworks','websites','videos','game_modes','multiplayer_details','protondb','total_rating_count')))
    game=memo.get(key) if key else None
    if game is None:
        game=_game_rich(pick)
        if key:
            if len(memo)>=16384:memo.clear()
            memo[key]=game
    release={k:pick(k) for k in _RELEASE_KEYS if pick(k) not in (None,'')}
    if isinstance(pick('build_behind'),bool):release['build_behind']=pick('build_behind')
    return {**game,**release} if release else game


def apply_rich_artwork(artwork, rich):
    out=dict(artwork or {});arts=list((rich or {}).get('artworks') or [])
    # GameSourceHub's wide ``background`` is the Steam hero (same role map as its
    # media service); artworks only fill what is still missing.
    bg=out.get('background') if isinstance(out.get('background'),str) else ''
    if not out.get('hero') and (bg or arts):out['hero']=bg or arts[0]
    if not out.get('header') and (arts or bg):out['header']=arts[0] if arts else bg
    return out


def rich_languages(rich):
    return [str(x.get('language') or x.get('locale') or '').strip() for x in (rich or {}).get('language_supports') or [] if str(x.get('language') or x.get('locale') or '').strip()]


def merge_rich_sources(sources):
    """Aggregate transient GSH metadata once at game level."""
    rich=[s.get('_gsh_rich') for s in sources or [] if isinstance(s.get('_gsh_rich'),dict)]
    if not rich:return {}
    out={};list_keys=('language_supports','artworks','websites','videos','game_modes','themes','franchises','collections','player_perspectives','alternative_names')
    for key in list_keys:
        vals=[];seen=set()
        for row in rich:
            for val in row.get(key) or []:
                token=str(val.get('locale') or val.get('url') or val.get('video_id') or val) if isinstance(val,dict) else str(val)
                token=token.casefold()
                if token and token not in seen:seen.add(token);vals.append(val)
        if vals:out[key]=vals[:64 if key=='language_supports' else 24]
    for key in ('multiplayer_details','game_type','game_status','igdb_url','parent_game_id','rating','rating_count','aggregated_rating','aggregated_rating_count','total_rating','total_rating_count','coop_slots','multi_slots','steam_build_posted','steam_build_latest','build_behind','protondb'):
        value=next((row.get(key) for row in rich if row.get(key) not in (None,'',[],{})),None)
        if value not in (None,'',[],{}):out[key]=value
    return out
