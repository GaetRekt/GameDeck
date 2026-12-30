"""What the install window says before « Installer » for a Windows game: the Proton it will start with, the anti-cheat
the game is known to carry, and its ProtonDB rating, each only when it is known.

* The Proton: the one the update keeps (the game's own), else the « Version Proton préférée » of the settings when it is
  installed, else GameDeck's default (the newest GE-Proton first, `compat.CompatibilityManager._key`).
* The anti-cheat: AreWeAntiCheatYet's public list (``games.json``, MIT licence), read at most once a week and kept as a
  small index by Steam AppID and by name in ``anticheat-index.json``; VAC is left out (it runs under Proton).
* ProtonDB: the rating the catalogue already carries (GameSourceHub), else ProtonDB's public summary for the Steam AppID,
  kept thirty days per AppID in ``protondb-summaries.json`` (a failure is kept a day).

Asked once when the window opens for a game, never per press; any failure is silent and leaves the line out.
"""
import json
import re
import threading
import time
from pathlib import Path

ANTICHEAT_URL = 'https://raw.githubusercontent.com/AreWeAntiCheatYet/AreWeAntiCheatYet/HEAD/games.json'
PROTONDB_URL = 'https://www.protondb.com/api/v1/reports/summaries/{}.json'
WEEK, MONTH, DAY, HOUR = 7 * 86400, 30 * 86400, 86400, 3600
STATUSES = ('Supported', 'Running', 'Planned', 'Broken', 'Denied')
TIERS = ('platinum', 'gold', 'silver', 'bronze', 'borked', 'native', 'pending')
KEEP_SUMMARIES = 2000
_lock = threading.Lock()
_index_memory = {}


def _now():
    return time.time()


def norm(title):
    """A name as both lists can meet it: lower case, letters and digits only, « The » and edition words left out."""
    text = re.sub(r'[\u2122\u00ae\u00a9]', '', str(title or '')).casefold()
    text = re.sub(r'\b(the|game of the year|goty|definitive|complete|remastered|edition)\b', ' ', text)
    return re.sub(r'[^0-9a-z]+', '', text)[:120]


def _appid(value):
    try:
        appid = int(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0
    return appid if 0 < appid < 2 ** 31 else 0


def _read(path):
    try:
        doc = json.loads(Path(path).read_text(encoding='utf-8'))
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path, doc):
    from .atomic_io import atomic_write_text
    try:
        atomic_write_text(Path(path), json.dumps(doc, separators=(',', ':')), 0o600)
    except OSError:
        pass


def build_index(games):
    """{'steam': {appid: row}, 'names': {norm: row}} from AreWeAntiCheatYet's list; a row is {'status', 'anticheats'}."""
    steam, names = {}, {}
    for game in games if isinstance(games, list) else []:
        if not isinstance(game, dict) or game.get('status') not in STATUSES:
            continue
        cheats = [str(a)[:48] for a in game.get('anticheats') or [] if isinstance(a, str) and a.strip() and a.strip() != 'VAC'][:4]
        if not cheats:
            continue
        row = {'status': game['status'], 'anticheats': cheats}
        appid = _appid(((game.get('storeIds') or {}).get('steam') if isinstance(game.get('storeIds'), dict) else 0))
        if appid:
            steam[str(appid)] = row
        key = norm(game.get('name'))
        if key:
            names.setdefault(key, row)
    return {'steam': steam, 'names': names}


def anticheat_index(folder, *, fetch=None, clock=_now):
    """The index, refreshed when older than a week (a failed refresh is tried again after an hour)."""
    path = Path(folder) / 'anticheat-index.json'
    with _lock:
        doc = _index_memory.get(str(path)) or _read(path)
        age = clock() - float(doc.get('fetched_at') or 0)
        tried = clock() - float(doc.get('tried_at') or 0)
        if age < WEEK or tried < HOUR:
            _index_memory[str(path)] = doc
            return doc
        if fetch is None:
            from .secure_fetch import fetch_json as fetch
        try:
            games, _ = fetch(ANTICHEAT_URL, headers={'User-Agent': 'GameDeck/2.2', 'Accept': 'application/json'}, timeout=8, max_bytes=8 * 1024 * 1024)
            fresh = build_index(games)
            if not fresh['steam'] and not fresh['names']:
                raise ValueError('empty list')
            doc = {**fresh, 'fetched_at': clock(), 'tried_at': clock()}
        except Exception:
            doc = {**doc, 'tried_at': clock()}
        _write(path, doc)
        _index_memory[str(path)] = doc
        return doc


def anticheat(folder, appid, title, **kw):
    """{'status', 'anticheats'} for the game, by Steam AppID first, else by name; None when the list does not name it."""
    index = anticheat_index(folder, **kw)
    appid = _appid(appid)
    row = (index.get('steam') or {}).get(str(appid)) if appid else None
    return row or ((index.get('names') or {}).get(norm(title)) if norm(title) else None) or None


def summary_row(doc):
    """{'tier', 'total'} from a ProtonDB or GameSourceHub summary; None when it names no known rating."""
    if not isinstance(doc, dict):
        return None
    tier = str(doc.get('tier') or doc.get('trendingTier') or '').casefold()
    if tier not in TIERS:
        return None
    total = doc.get('total')
    return {'tier': tier, 'total': int(total) if isinstance(total, int) and not isinstance(total, bool) and total >= 0 else 0}


def protondb(folder, appid, *, fetch=None, clock=_now):
    """ProtonDB's rating for a Steam AppID, kept thirty days (a failure a day); None when unknown."""
    appid = _appid(appid)
    if not appid:
        return None
    path = Path(folder) / 'protondb-summaries.json'
    with _lock:
        doc = _read(path)
        hit = doc.get(str(appid)) if isinstance(doc.get(str(appid)), dict) else None
        if hit and clock() - float(hit.get('at') or 0) < (MONTH if hit.get('row') else DAY):
            return hit.get('row')
        if fetch is None:
            from .secure_fetch import fetch_json as fetch
        try:
            raw, _ = fetch(PROTONDB_URL.format(appid), headers={'User-Agent': 'GameDeck/2.2', 'Accept': 'application/json'}, timeout=5, max_bytes=64 * 1024)
            row = summary_row(raw)
        except Exception:
            row = None
        doc[str(appid)] = {'at': clock(), 'row': row}
        if len(doc) > KEEP_SUMMARIES:
            for key in sorted(doc, key=lambda k: float((doc[k] or {}).get('at') or 0))[:len(doc) - KEEP_SUMMARIES]:
                doc.pop(key, None)
        _write(path, doc)
        return row


def planned_tool(app, game_id=''):
    """The name of the Proton the installation (or the game's update) will start with, '' when none is installed."""
    tools = app.compat.discover() if getattr(app, 'compat', None) else []
    if not tools:
        return ''
    game = app.library.get(game_id) if game_id else None
    own = str((game or {}).get('compat_tool') or '')
    preferred = str((app.settings.get() or {}).get('preferred_compat') or 'auto')
    for wanted in (own, '' if preferred == 'auto' else preferred):
        tool = next((t for t in tools if wanted and str(t.get('path') or '') == wanted), None)
        if tool:
            return str(tool.get('name') or '')
    return str(tools[0].get('name') or '')


def install_facts(app, steam_appid=0, title='', game_id='', known_protondb=None, **kw):
    folder = Path(app.settings_dir)
    rating = summary_row(known_protondb) or protondb(folder, steam_appid, **kw)
    return {'ok': True, 'tool': planned_tool(app, game_id), 'anticheat': anticheat(folder, steam_appid, title, **kw), 'protondb': rating}
