"""The platform a catalogue game is said to be on, in the console's merged store.

GameDeck said « pc » for every game it gave to ``nova.stores``. Its catalogue also holds console games packed to run here:
« The Legend of Zelda: Breath of the Wild – v1.5.0 + Cemu », « Link's Awakening – v1.0.1 + Yuzu Emu for PC », « Ocarina of
Time [SOH Native Port] ». NovaHome put them in its row of PC games, beside games made for a PC, and away from the same game
in the row of its console. Now such a game is said to be on its console (ROMDeck's system ids: ``wiiu``, ``switch``,
``n64``…), with what GameDeck gives of it (``emulator``: the game and an emulator; ``port``: a port or a recompilation).

A game is a console game packed for here only when GameDeck knows it, never by its name:
- it is not a Steam app (a Steam app is a PC game, whatever else it came out on);
- its identity names a console (« Wii U », « Nintendo 64 »…), and no other PC sign than the package's own system;
- and one of its releases says it: an emulator after the game's name (as console_editions reads it, a dash too), a port or
  a recompilation (« Native Port », « Recomp », « Ship of Harkinian »), the source's execution context, or a game Nintendo
  publishes (Nintendo publishes no game for a PC).
The console: the one its emulator plays (Cemu: Wii U), else the earliest of its identity's consoles (Ocarina of Time: the
Nintendo 64). Anything less sure stays « pc »: a false console is worse than the PC row.

What the identity itself is on, asked of GameSourceHub (``identity_platforms``), is read with the row's own list,
and two rules come first:
- a release that says it is a recompilation (« [Recomp] », « Recompiled for PC », « mkw-recomp ») is the port of its
  identity's console, whatever « PC » the site writes on all its releases (Super Mario Galaxy [Recomp]: the Wii;
  Bloodborne Recompiled: the PlayStation 4);
- an identity on consoles only, with no version for a PC, is a console game (Lost Odyssey: the Xbox 360), packed here
  with what runs it (« emulator ») unless a release says it is a port.
"""
from __future__ import annotations

import re

# identity names (IGDB's, as GameSourceHub gives them) → ROMDeck's system ids, oldest first (the earliest wins)
CONSOLES = (
    ('atari 2600', 'atari2600'), ('nintendo entertainment system', 'nes'), ('family computer', 'nes'), ('sega master system', 'sms'),
    ('turbografx-16/pc engine', 'pce'), ('sega mega drive/genesis', 'genesis'), ('game boy color', 'gbc'), ('game boy advance', 'gba'),
    ('game boy', 'gb'), ('super nintendo entertainment system', 'snes'), ('super famicom', 'snes'), ('sega saturn', 'saturn'),
    ('playstation portable', 'psp'), ('playstation vita', 'psvita'), ('playstation 2', 'ps2'), ('playstation 3', 'ps3'),
    ('playstation 4', 'ps4'), ('playstation 5', 'ps5'), ('playstation', 'psx'), ('nintendo 64', 'n64'), ('dreamcast', 'dreamcast'),
    ('nintendo gamecube', 'gc'), ('xbox 360', 'xbox360'), ('xbox one', 'xboxone'), ('xbox series x|s', 'xboxseries'), ('xbox', 'xbox'),
    ('nintendo ds', 'nds'), ('nintendo 3ds', '3ds'), ('wii u', 'wiiu'), ('wii', 'wii'), ('nintendo switch 2', 'switch2'),
    ('nintendo switch', 'switch'),
)
ORDER = ('atari2600', 'nes', 'sms', 'pce', 'genesis', 'gb', 'snes', 'saturn', 'psx', 'n64', 'gbc', 'dreamcast', 'ps2', 'gba', 'gc',
         'xbox', 'nds', 'psp', 'xbox360', 'ps3', 'wii', '3ds', 'psvita', 'wiiu', 'ps4', 'xboxone', 'switch', 'ps5', 'xboxseries', 'switch2')
_AGE = {sid: n for n, sid in enumerate(ORDER)}
_BY_NAME = dict(CONSOLES)
_PC = {'pc', 'pc (microsoft windows)', 'windows', 'linux', 'mac', 'macos', 'dos', 'steamvr', 'android', 'ios', 'web browser'}
_EMULATORS = (
    (r'cemu', 'wiiu'), (r'yuzu|ryujinx|suyu|sudachi|torzu|citron|eden|switch(?:\s*2)?\s+emu(?:lators?|s)?', 'switch'),
    (r'rpcs3', 'ps3'), (r'shadps4', 'ps4'), (r'xenia', 'xbox360'), (r'citra|lime3ds', '3ds'), (r'pcsx2', 'ps2'), (r'ppsspp', 'psp'),
    (r'vita3k', 'psvita'), (r'duckstation', 'psx'), (r'xemu', 'xbox'), (r'redream|flycast', 'dreamcast'), (r'dolphin', 'dolphin'),
)
_EMULATOR = re.compile(r'\b(' + '|'.join(f'(?:{p})' for p, _ in _EMULATORS) + r')\b', re.I)
_TAIL = re.compile(r'[(\[+–—]|\s-\s')     # the emulator comes after the game's name (« Xenia's Ark » is a PC game)
_RECOMP = re.compile(r'\brecomp(?:iled|ilation)?\b', re.I)
_IDENTITY_PC = {'pc', 'pc (microsoft windows)', 'windows', 'linux', 'mac', 'macos', 'dos'}
_PORT = re.compile(r'\b(?:native\s+port|pc\s+port|recomp(?:iled|ilation)?|decomp(?:iled|ilation)?|ship\s+of\s+harkinian|soh)\b', re.I)


def _console_of(name) -> str:
    return _BY_NAME.get(str(name or '').strip().lower(), '')


def _texts(source):
    return [str(source.get(k) or '') for k in ('release_title', 'title') if source.get(k)]


def _emulated(source) -> list:
    out = []
    for text in _texts(source):
        start = _TAIL.search(text)
        if not start:
            continue
        for m in _EMULATOR.finditer(text, start.start()):
            word = m.group(1).lower()
            out.extend(sid for pattern, sid in _EMULATORS if re.fullmatch(pattern, word, re.I))
    return out


def _identity(game):
    """The identity's platform names when GameSourceHub (or IGDB) told them; None otherwise, the identity then wished for."""
    from . import identity_platforms
    alias = identity_platforms.alias_of(game)
    names = identity_platforms.known(alias)
    if names is None:
        identity_platforms.want(alias)
    return names


def _card(game) -> bool:
    """A card of GameSourceHub's shelves: an identity (« pc:igdb:N »), no release of its own."""
    return not game.get('sources') and bool(re.fullmatch(r'pc:igdb:\d{1,10}', str(game.get('id') or '')))


def origin_platform(game, identity=None) -> tuple:
    """``_origin`` (below), and what the catalogue's rows taught of an identity's form: A card of
    GameSourceHub's shelves has no release of its own, so « Super Mario Galaxy » said « Avec émulateur » where the
    Catalogue's only release of it is « [Recomp] »: a card takes the form its catalogue rows were seen with."""
    platform, kind = _origin(game, identity)
    if platform == 'pc' or not isinstance(game, dict):
        return platform, kind
    from . import identity_platforms
    alias = identity_platforms.alias_of(game)
    if _card(game):
        seen = identity_platforms.form_of(alias, platform)
        return platform, seen or kind
    if kind:
        identity_platforms.keep_form(alias, platform, kind)
    return platform, kind


def learn_forms(catalog, cards) -> None:
    """What the catalogue's own game of a card says of its form, for the cards whose form no row was seen with yet: right
    after a start none was, and « Super Mario Galaxy » said « Avec émulateur » until a search showed its « [Recomp] »."""
    from . import identity_platforms
    from .discovery_card_entry import entry_of_card
    for card in cards:
        if not _card(card):
            continue
        platform, _ = _origin(card)
        if platform != 'pc' and not identity_platforms.form_of(identity_platforms.alias_of(card), platform):
            origin_platform(entry_of_card(catalog, card['id']))


def _origin(game, identity=None) -> tuple:
    """(platform, what GameDeck gives of it): ('pc', '') for a PC game; ('wiiu', 'emulator'), ('n64', 'port')… for a console
    game packed to run here. ``game`` is a catalogue row (with its ``sources``) or a GameSourceHub card. ``identity``: the
    identity's platform names (tests); by default what ``identity_platforms`` keeps."""
    if not isinstance(game, dict):
        return 'pc', ''
    try:
        if int(game.get('store_appid') or 0) > 0:
            return 'pc', ''
    except (TypeError, ValueError):
        pass
    if not game.get('sources') and str(game.get('id') or '').startswith('pc:steam:'):
        return 'pc', ''   # A card that is a Steam app
    raw = game.get('sources')
    sources = [s for s in raw if isinstance(s, dict)] if isinstance(raw, list) else []
    rows = sources or [game]
    consoles, pc_sign = set(), False
    for row in rows:
        for name in row.get('platforms') or []:
            sid = _console_of(name)
            if sid:
                consoles.add(sid)
            elif str(name or '').strip().lower() in {'pc', 'pc (microsoft windows)'} and not _emulated(row) and not any(_PORT.search(t) for t in _texts(row)):
                pc_sign = True   # « PC » in the identity of a release that is not a console bundle: a PC game
        ext = row.get('external_ids') if isinstance(row.get('external_ids'), dict) else {}
        if ext.get('steam_appid') or str(row.get('canonical_game_id') or '').startswith('pc:steam:'):
            return 'pc', ''
    names = identity if identity is not None else _identity(game)
    if names is None and _card(game):
        # A card of GameSourceHub's shelves is an identity, its platforms the identity's (the sites'
        # tags only ever add a PC to them): Super Mario Galaxy « Wii, Wii U », Gran Turismo 3 « PlayStation 2 » are console
        # games from the first answer; « PC, windows, Wii U, Nintendo Switch » waits for IGDB's own list
        own = [str(n or '').strip().lower() for n in game.get('platforms') or []]
        if own and not any(n in _PC for n in own) and any(_console_of(n) for n in own):
            names = list(game.get('platforms'))
    named = [str(n or '').strip().lower() for n in names or []]
    consoles |= {sid for sid in map(_console_of, named) if sid}
    if not consoles:
        return 'pc', ''
    emulated = [sid for row in rows for sid in _emulated(row)]
    ported = any(_PORT.search(t) for row in rows for t in _texts(row))
    if any(_RECOMP.search(t) for row in rows for t in _texts(row)):
        return min(consoles, key=lambda s: _AGE.get(s, 99)), 'port'   # A recompilation is its console's port
    if named and not any(n in _IDENTITY_PC for n in named):
        # The identity has no version for a PC: a console game, whatever the site's tags say
        played = sorted({('wii' if 'wii' in consoles else 'gc') if sid == 'dolphin' else sid for sid in emulated} & consoles, key=lambda s: _AGE.get(s, 99))
        return (played[0] if played else min(consoles, key=lambda s: _AGE.get(s, 99))), 'port' if ported and not emulated else 'emulator'
    if pc_sign:
        return 'pc', ''
    context = any(str((row.get('execution_context') or {}).get('family') or '') == 'console' or (row.get('execution_context') or {}).get('requires_emulator') is True
                  for row in rows if isinstance(row.get('execution_context'), dict))
    nintendo = any('nintendo' == str(p or '').strip().lower() for row in rows for p in (row.get('publishers') or []))
    if not (emulated or ported or context or nintendo):
        return 'pc', ''
    played = sorted({('wii' if 'wii' in consoles else 'gc') if sid == 'dolphin' else sid for sid in emulated} & consoles or set(), key=lambda s: _AGE.get(s, 99))
    platform = played[0] if played else min(consoles, key=lambda s: _AGE.get(s, 99))
    return platform, 'emulator' if emulated and not ported else 'port' if ported else ''
