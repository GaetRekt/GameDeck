"""Steam library capsules use title-bearing store assets, never shortcut IDs."""
import re

_STEAM_ART = re.compile(r'^https://(?:steamcdn-a\.akamaihd\.net|cdn\.(?:cloudflare|akamai)\.steamstatic\.com|shared\.akamai\.steamstatic\.com/store_item_assets)/steam/apps/(\d+)/')


def steam_official_appid(entry):
    """The Steam game whose official pictures fit this entry: its store appid, or else the one every Steam picture of
    the entry already names (Mini Metro's logo was Steam's 287980 while the entry had no store appid). 0 when unsure."""
    if not isinstance(entry, dict) or entry.get('identity_unreliable'): return 0
    aid = entry.get('store_appid')
    if type(aid) is int and 0 < aid < 0x80000000: return aid
    art = entry.get('artwork') if isinstance(entry.get('artwork'), dict) else {}
    found = {int(m.group(1)) for v in art.values() if isinstance(v, str) for m in [_STEAM_ART.match(v)] if m}
    return found.pop() if len(found) == 1 and 0 < next(iter(found)) < 0x80000000 else 0


def steam_capsule_candidate(entry):
    aid = entry.get('store_appid')
    manual = entry.get('artwork_manual');manual = manual if isinstance(manual, list) else []
    metadata = entry.get('artwork_meta');metadata = metadata.get('header') if isinstance(metadata, dict) else {}
    metadata = metadata if isinstance(metadata, dict) else {}
    if ('header' in manual or metadata.get('manual') is True or entry.get('identity_unreliable')
            or type(aid) is not int or not 0 < aid < 0x80000000):
        return None
    url = f'https://steamcdn-a.akamaihd.net/steam/apps/{aid}/header.jpg'
    return ('header', url, {'role': 'header', 'catalogRole': 'capsule', 'provider': 'Steam', 'url': url})


def steam_hero_candidate(entry):  # Steam's own wide background — never for a manual one
    manual = entry.get('artwork_manual') if isinstance(entry.get('artwork_manual'), list) else []
    aid = steam_official_appid(entry)
    url = f'https://steamcdn-a.akamaihd.net/steam/apps/{aid}/library_hero.jpg'
    return None if 'hero' in manual or not aid else ('hero', url, {'role': 'hero', 'provider': 'Steam', 'url': url})


def steam_logo_candidate(entry):  # Steam's own transparent logo — never for a manual one
    manual = entry.get('artwork_manual') if isinstance(entry.get('artwork_manual'), list) else []
    aid = steam_official_appid(entry)
    url = f'https://steamcdn-a.akamaihd.net/steam/apps/{aid}/logo.png'
    return None if 'logo' in manual or not aid else ('logo', url, {'role': 'logo', 'provider': 'Steam', 'url': url})


def store_capsule_candidate(app, entry):
    """For a cover, the Steam store's own portrait capsule first (recent apps keep it under a hashed path that
    only the store API names); a source's « cover » may be a header."""
    aid = entry.get('store_appid')
    manual = entry.get('artwork_manual');manual = manual if isinstance(manual, list) else []
    service = getattr(app, 'steam_capsules', None)
    if service is None or 'cover' in manual or entry.get('identity_unreliable') or type(aid) is not int or not 0 < aid < 0x80000000:
        return None
    url = str((service.covers([aid]) or {}).get(str(aid)) or '')
    return ('cover', url, {'role': 'cover', 'provider': 'Steam', 'url': url}) if url else None
