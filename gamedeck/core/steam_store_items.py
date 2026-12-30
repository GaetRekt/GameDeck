"""What a game's sheet takes from Steam's store beside its page (``IStoreBrowseService/GetItems``, no key): the players'
reviews, the end of a promotion, the day the game came out and the day it came to Steam, the systems Steam sells it for and
its logo. It is the call NovaHome's Découvrir asks for the same game, read the same way, so that a game shows the same facts
wherever it opens (the store's rule of facts: ``src/core/storeFactsRule.ts``). Text and numbers only; never an install."""
import json
import re
import time
import urllib.parse

API = 'https://api.steampowered.com/IStoreBrowseService/GetItems/v1/'
ASSETS = 'https://shared.akamai.steamstatic.com/store_item_assets/'
_FILE = re.compile(r'^(?:[0-9a-f]{40}/)?[A-Za-z0-9_.-]{1,80}\.(?:jpg|png)$')


def country(cc):
    """Two capital letters (the console's store), else France (the Catalogue's own default)."""
    cc = str(cc or '').strip().upper()
    return cc if re.fullmatch(r'[A-Z]{2}', cc) else 'FR'


def items_url(aid, language, cc):
    """The address of GetItems for one app, in the language and the country of the console's store."""
    payload = {'ids': [{'appid': int(aid)}], 'context': {'language': str(language), 'country_code': country(cc)},
               'data_request': {'include_basic_info': True, 'include_release': True, 'include_platforms': True,
                                'include_all_purchase_options': True, 'include_reviews': True, 'include_assets': True,
                                'include_categories': True, 'include_ratings': True, 'include_supported_languages': True}}
    return API + '?' + urllib.parse.urlencode({'input_json': json.dumps(payload, separators=(',', ':'))})


def _day(v):
    return time.strftime('%Y-%m-%d', time.gmtime(v)) if isinstance(v, int) and not isinstance(v, bool) and 0 < v < 4102444800 else ''


def item_facts(doc, aid):
    """The facts of app ``aid`` in a GetItems answer: ``steam_reviews`` ({pct, count, score?}), ``steam_promo_ends`` (unix
    seconds), ``steam_release`` ({first?, steam?, soon?}), ``steam_runs`` ('linux' | 'proton'), ``steam_logo``, ``steam_hero``, ``steam_age`` (the rating of that
    country, None for none); {} when Steam
    did not answer for that app. Also, as Découvrir reads them (the shared module of Steam's texts, ``src/shared/storeText.ts``):
    ``steam_name`` (a title naming its year), ``steam_short`` (its short text, '' for none), ``steam_player_ids`` and ``steam_controller_ids`` (Steam's categories: the
    modes and the controller), ``steam_deck`` (the Steam Deck's verdict, 1 to 3), ``steam_languages`` (each language's
    interface, subtitles and voices)."""
    items = ((doc or {}).get('response') or {}).get('store_items') if isinstance(doc, dict) else None
    it = next((x for x in items or [] if isinstance(x, dict) and x.get('appid') == aid and x.get('success') in (1, None)), None)
    if not it:
        return {}
    out = {}
    rv = (it.get('reviews') or {}).get('summary_filtered') if isinstance(it.get('reviews'), dict) else None
    if isinstance(rv, dict) and isinstance(rv.get('percent_positive'), int) and isinstance(rv.get('review_count'), int):
        if 0 <= rv['percent_positive'] <= 100 and rv['review_count'] > 0:
            out['steam_reviews'] = {'pct': rv['percent_positive'], 'count': rv['review_count'],
                                    **({'score': rv['review_score']} if isinstance(rv.get('review_score'), int) and 1 <= rv['review_score'] <= 9 else {})}
    best = it.get('best_purchase_option') if isinstance(it.get('best_purchase_option'), dict) else None
    if best:
        ends = [x.get('discount_end_date') for x in best.get('active_discounts') or [] if isinstance(x, dict)]
        ends = [e for e in ends if isinstance(e, int) and not isinstance(e, bool) and e > 0]
        if ends:
            out['steam_promo_ends'] = min(ends)
    rel = it.get('release') if isinstance(it.get('release'), dict) else {}
    release = {}
    first, on_steam = _day(rel.get('original_release_date')), _day(rel.get('steam_release_date'))
    if first:
        release['first'] = first
    if on_steam:
        release['steam'] = on_steam
    if rel.get('is_coming_soon') is True:
        release['soon'] = True
    if release:
        out['steam_release'] = release
    pl = it.get('platforms') if isinstance(it.get('platforms'), dict) else {}
    if pl.get('steamos_linux') is True:
        out['steam_runs'] = 'linux'
    elif pl.get('windows') is True:
        out['steam_runs'] = 'proton'
    name = it.get('name')
    if isinstance(name, str) and 0 < len(name.strip()) <= 200:
        out['steam_name'] = name.strip()
    # Steam's short text as GetItems gives it — the one Découvrir reads for the same game (none for Metro 2033, whose sheet
    # then says its long page's, as Découvrir's does): ``steam_short``, '' when Steam has none in that language
    info = it.get('basic_info') if isinstance(it.get('basic_info'), dict) else {}
    short = re.sub(r'\s+', ' ', re.sub(r'<[^>]{0,200}>', ' ', str(info.get('short_description') or ''))).strip()
    out['steam_short'] = short[:1200]
    cats = it.get('categories') if isinstance(it.get('categories'), dict) else {}
    for key, field in (('supported_player_categoryids', 'steam_player_ids'), ('controller_categoryids', 'steam_controller_ids')):
        ids = [x for x in cats.get(key) or [] if isinstance(x, int) and not isinstance(x, bool) and 0 < x < 1000][:32]
        if ids:
            out[field] = ids
    deck = pl.get('steam_deck_compat_category')
    if isinstance(deck, int) and not isinstance(deck, bool) and 1 <= deck <= 3:
        out['steam_deck'] = deck
    langs = []
    for x in it.get('supported_languages') or []:
        if isinstance(x, dict) and isinstance(x.get('elanguage'), int) and not isinstance(x.get('elanguage'), bool):
            langs.append({'elanguage': x['elanguage'], 'supported': x.get('supported') is True,
                          'subtitles': x.get('subtitles') is True, 'full_audio': x.get('full_audio') is True})
    if langs:
        out['steam_languages'] = langs[:40]
    a = it.get('assets') if isinstance(it.get('assets'), dict) else {}
    fmt, logo = str(a.get('asset_url_format') or ''), a.get('library_logo')
    if fmt.startswith(f'steam/apps/{aid}/') and fmt.count('${FILENAME}') == 1 and len(fmt) <= 200:
        # The wide picture at its own address: a recent game has none at Steam's old fixed one
        for name, file in (('steam_logo', logo), ('steam_hero', a.get('library_hero'))):
            if isinstance(file, str) and _FILE.match(file):
                out[name] = ASSETS + fmt.replace('${FILENAME}', file)
    # The age rating Steam shows in the country of the console, else none: the page's list has every board's, and a
    # French sheet said « USK 18 » where Découvrir, which reads this one, said nothing
    rating = it.get('game_rating') if isinstance(it.get('game_rating'), dict) else {}
    board, value = re.search(r'/game_ratings/(PEGI|ESRB|USK|CERO)/', str(rating.get('image_url') or ''), re.I), str(rating.get('rating') or '').strip()
    out['steam_age'] = {'board': board.group(1).lower(), 'value': value.upper()} if board and re.fullmatch(r'[0-9]{1,2}|[A-Za-z]{1,4}', value) else None
    return out
