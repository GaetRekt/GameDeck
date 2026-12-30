"""Structured language/DLC/bonus/multiplayer traits for releases."""
import re
from .release_metadata_shared import _norm_spaces
from .release_content import extract_content_kind

_LANGUAGE_ALIASES = {
    'en':'English','eng':'English','english':'English',
    'fr':'Français','fra':'Français','fre':'Français','french':'Français','français':'Français','francais':'Français',
    'de':'Deutsch','deu':'Deutsch','ger':'Deutsch','german':'Deutsch','deutsch':'Deutsch',
    'es':'Español','spa':'Español','spanish':'Español','español':'Español','espanol':'Español',
    'it':'Italiano','ita':'Italiano','italian':'Italiano','italiano':'Italiano',
    'pt':'Português','por':'Português','portuguese':'Português','português':'Português',
    'pt-br':'Português (Brasil)','brazilian portuguese':'Português (Brasil)',
    'ru':'Русский','rus':'Русский','russian':'Русский','русский':'Русский',
    'ja':'日本語','jpn':'日本語','japanese':'日本語','日本語':'日本語',
    'ko':'한국어','kor':'한국어','korean':'한국어','한국어':'한국어',
    'zh':'中文','zho':'中文','chi':'中文','chinese':'中文','中文':'中文',
    'pl':'Polski','pol':'Polski','polish':'Polski','polski':'Polski',
    'tr':'Türkçe','tur':'Türkçe','turkish':'Türkçe','türkçe':'Türkçe',
    'nl':'Nederlands','dut':'Nederlands','nld':'Nederlands','dutch':'Nederlands','nederlands':'Nederlands',
    'cs':'Čeština','cze':'Čeština','ces':'Čeština','czech':'Čeština','čeština':'Čeština',
    'uk':'Українська','ukr':'Українська','ukrainian':'Українська','українська':'Українська',
}

def _trait_list(*values, limit=32):
    out=[]
    for value in values:
        if isinstance(value, str):
            seq=re.split(r'[,;/|]', value)
        elif isinstance(value, dict):
            # Structured manifests often represent languages/DLC/bonuses as
            # {name/title/label/code: ...}.  Preserve the human value without
            # exposing arbitrary nested metadata in the catalogue UI.
            picked=next((value.get(k) for k in ('name','title','label','code','id') if value.get(k) not in (None,'')),None)
            seq=[picked] if picked is not None else []
        elif isinstance(value, (list,tuple,set)):
            seq=value
        else:
            continue
        for x in seq:
            if isinstance(x,dict):
                x=next((x.get(k) for k in ('name','title','label','code','id') if x.get(k) not in (None,'')), '')
            x=_norm_spaces(x)
            if not x: continue
            pretty=_LANGUAGE_ALIASES.get(x.casefold(), x[:64])
            if pretty.casefold() not in {y.casefold() for y in out}: out.append(pretty)
            if len(out)>=limit: return out
    return out

def extract_release_traits(raw, *metadata):
    """Return non-destructive release facts inferred from title + structured metadata.

    Structured fields win. Text inference is used only for explicit markers such as
    [GOG], MULTi6, Goldberg, + All DLC or + Bonus.
    """
    text=str(raw or '')
    docs=[x for x in metadata if isinstance(x,dict)]
    def first(*keys):
        for d in docs:
            for k in keys:
                v=d.get(k)
                if v not in (None,'',[],{}): return v
        return None
    languages=_trait_list(first('languages','language','langs','language_codes','languageNames'))
    count=0
    try: count=max(0,int(first('language_count','languages_count','multi_language_count') or 0))
    except (TypeError,ValueError): count=0
    mm=re.search(r'(?i)(?<![A-Za-z0-9])MULTi\s*(\d{1,2})?(?![A-Za-z0-9])',text)
    # Explicit language names are stronger than a noisy title count.
    if languages: count=len(languages)
    elif not count and mm and mm.group(1): count=int(mm.group(1))

    store=str(first('release_store','store_name','store_label','distribution') or '').strip()
    # A scraper may encode the storefront in its source name (e.g. GoG Revived)
    # even when the release title itself has no [GOG] marker.
    origin_hint=' '.join(str(first(k) or '') for k in ('source','origin_source','source_name','provider_name'))
    if not store and re.search(r'(?i)(?:^|[^a-z])gog(?:[^a-z]|$)',origin_hint): store='GOG'
    if not store:
        markers=[('GOG',r'(?i)(?:\[GOG\]|\bGOG\s+(?:repack|version|release|problem fixed)\b)'),
                 ('SteamRIP',r'(?i)(?:\[SteamRip\]|\bSteamRIP\b)'),
                 ('FitGirl',r'(?i)(?:\[FitGirl\]|\bFitGirl\b)'),
                 ('DODI',r'(?i)(?:\[DODI\]|\bDODI\b)'),
                 ('Online-Fix',r'(?i)(?:\[Online[- ]?Fix\]|\bOnline[- ]?Fix\b)')]
        store=next((name for name,pat in markers if re.search(pat,text)), '')
    emulator=str(first('emulator','steam_emulator','emu') or '').strip()
    if not emulator and re.search(r'(?i)\bGoldberg(?:\s+Steam\s+Emu(?:lator)?)?\b',text): emulator='Goldberg'

    multiplayer=first('multiplayer')
    if not isinstance(multiplayer,bool):
        multiplayer=True if re.search(r'(?i)(?<![A-Za-z])multiplayer(?![A-Za-z])',text) else None
    coop=first('coop','co_op')
    if not isinstance(coop,bool):
        coop=True if re.search(r'(?i)(?:\bco[- ]?op(?:erative)?\b|\bcoop\b)',text) else None

    dlcs=_trait_list(first('dlcs','dlc_names'),limit=64)
    all_dlcs=first('all_dlcs','all_dlc','includes_all_dlcs')
    all_dlcs=all_dlcs if isinstance(all_dlcs,bool) else bool(re.search(r'(?i)\+\s*all\s+DLCs?\b',text))
    dlc_count=0
    try: dlc_count=max(0,int(first('dlc_count','dlcs_count') or 0))
    except (TypeError,ValueError): dlc_count=0
    if not dlc_count:
        dm=re.search(r'(?i)\+\s*(\d{1,3})\s+DLCs?\b',text)
        if dm: dlc_count=int(dm.group(1))
        elif dlcs: dlc_count=len(dlcs)
    has_dlc=bool(all_dlcs or dlc_count or dlcs or re.search(r'(?i)(?:\+|\b)\s*DLCs?\b',text))

    bonuses=_trait_list(first('bonuses','bonus','bonus_names'),limit=64)
    bonus_count=0
    try: bonus_count=max(0,int(first('bonus_count','bonuses_count') or 0))
    except (TypeError,ValueError): bonus_count=0
    if not bonus_count:
        bm=re.search(r'(?i)\+\s*(\d{1,3})\s+Bonus(?:es)?\b',text)
        if bm: bonus_count=int(bm.group(1))
        elif bonuses: bonus_count=len(bonuses)
    has_bonus=bool(bonus_count or bonuses or re.search(r'(?i)(?:\+|\b)\s*Bonus(?:\s+Content|es)?\b',text))

    content_kind=extract_content_kind(text, *docs)

    release_group=str(first('release_group','group') or '').strip()
    if not release_group:
        candidates=re.findall(r'\[([^\]]{2,32})\]',text)
        ignore={'gog','goldberg','multi','multiplayer','wine','proton','dxvk','vkd3d','esync','fsync','native','unity3d','unreal engine 4','unreal engine 5'}
        for c in reversed(candidates):
            low=c.casefold().strip()
            if low in ignore or low.startswith('multi') or re.match(r'^v?\d',low): continue
            if re.fullmatch(r'[A-Za-z0-9_. !-]{2,32}',c): release_group=c.strip(); break
    return {
        'release_store': store[:64], 'emulator': emulator[:64],
        'languages': languages, 'language_count': count, 'multi_language': bool(mm or count>1),
        'multiplayer': multiplayer, 'coop': coop,
        'has_dlc': has_dlc, 'all_dlcs': bool(all_dlcs), 'dlc_count': dlc_count, 'dlcs': dlcs,
        'has_bonus': has_bonus, 'bonus_count': bonus_count, 'bonuses': bonuses,
        'release_group': release_group[:64], 'content_kind': content_kind,
    }
