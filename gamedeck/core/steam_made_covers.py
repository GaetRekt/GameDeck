"""The cover of a store tile when Steam only has its stand-in.

Steam has no portrait of its own for some older apps (FINAL FANTASY XIII-2, LIGHTNING RETURNS) and names one
`portrait.png`, which it makes of the banner: the banner in the middle, on its own blur. A tile showed it as the game's
cover. For such an app the online catalogue is asked for the game of that very Steam number, and its cover (IGDB's)
is the tile's; without one, the stand-in stays. Only the tiles' answer changes (`steam_store_covers`): what Steam has,
read by the library's pictures, stays Steam's.

An answer is kept for the session. A few apps a call and a few seconds at most, so that the page's answer (20 s on the
screen's side, every capsule of the screen in it) never waits on a slow catalogue; a catalogue that did not answer is not
asked again in that call, and that game not before five minutes."""
import re
import threading
import time

MADE = re.compile(r'/portrait\.png(?:\?t=\d+)?$')
IGDB = re.compile(r'^https://images\.igdb\.com/igdb/image/upload/t_[a-z0-9_]+/[A-Za-z0-9]+\.(?:jpg|png|webp)$')
ASKED_A_CALL = 4
SECONDS_A_CALL = 6.0
RETRY_AFTER = 300.0
KEPT = 2000


class MadeCovers:
    def __init__(self, title_of, ask, clock=time.monotonic):
        self.title_of, self.ask, self.clock = title_of, ask, clock   # title_of(appid) -> str; ask(title) -> the online catalogue's answer
        self.known, self.later, self.lock = {}, {}, threading.Lock()

    def _cover(self, appid):
        title = str(self.title_of(appid) or '').strip()
        if not title:
            return ''
        try:
            reply = self.ask(title)
        except Exception:
            return None
        if not isinstance(reply, dict) or reply.get('ok') is not True:
            return None
        same = [row for row in reply.get('items') or [] if isinstance(row, dict) and str(row.get('store_appid')) == str(appid)]
        art = same[0].get('artwork') if len(same) == 1 and isinstance(same[0].get('artwork'), dict) else {}
        url = str(art.get('cover') or '')
        return url if IGDB.match(url) else ''

    def better(self, covers):
        """`covers` (appid -> address, as SteamStoreCapsules gives them) with Steam's stand-ins replaced where the online
        catalogue has the game's cover."""
        out, asked, silent, start = dict(covers), 0, False, self.clock()
        for key, url in covers.items():
            if not isinstance(url, str) or not MADE.search(url) or not key.isdigit():
                continue
            with self.lock:
                found, wait = self.known.get(key), self.later.get(key, 0)
            now = self.clock()
            if found is None and not silent and asked < ASKED_A_CALL and now - start < SECONDS_A_CALL and now >= wait:
                asked += 1
                found = self._cover(int(key))
                with self.lock:
                    if found is None:   # no answer: not again in this call, this game not before a while
                        silent = True
                        if len(self.later) >= KEPT:
                            self.later.clear()
                        self.later[key] = self.clock() + RETRY_AFTER
                    else:
                        if len(self.known) >= KEPT:
                            self.known.clear()
                        self.known[key] = found
                        self.later.pop(key, None)
            if found:
                out[key] = found
        return out


def tile_covers(app, appids):
    """The covers of the store's tiles for these Steam numbers: Steam's capsule, or for its stand-in the game's cover."""
    covers = app.steam_capsules.covers(appids)
    made = getattr(app, 'made_covers', None)
    if made is None:
        from .gsh_discovery import query_discovery
        made = app.made_covers = MadeCovers(lambda appid: (app.catalog.by_store_appid(appid) or {}).get('title'),
                                            lambda title: query_discovery(app, 'games', {'search': title, 'limit': 8, 'sort': 'popular'}))
    return made.better(covers)
