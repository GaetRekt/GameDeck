"""What a source calls a genre, kept when it is one — and under one name.

The rows of the sources carry, in their genres, what their pages said near the word: « Full Version Pre-Installed
Game », « Action Developer: Some Studio », a build number, the name of whoever uploaded the version. Weighed on the
main source: 1 754 distinct values, about a thousand of which are no genre. And the same genre
comes under several names — « RPG », « rpg », « Role-playing (RPG) »; « Simulation », « Simulator » — which the
filter of the Store then listed twice.

Nothing here guesses: a value is dropped when it cannot be a genre (the rules below, each taken from values that
were met), cut where a studio was glued to it, and renamed only when it is in the table of names that mean the same.
"""
from __future__ import annotations

import re
from typing import Any

LIMIT = 40          # no genre is longer; what is, is a sentence
_SHORT = {'2d', '3d', '4x', 'vr', 'ar'}
_GLUED = re.compile(r'\s*\b(?:developers?|publishers?|genres?|release(?:d|\s+date)?)\s*:.*$', re.I | re.S)
_NOT = re.compile(
    r"pre[- ]?installed|^full version\b|\bdlcs?\b|\bcrack\b|\brepacks?\b|^no drm\b|^add-?ons?$|^official\s?servers$|^ty\s"
    r"|\bversion\s*:|\breleased\s+by\b|\bcs\.?rin|^\(?build\b|^v\d|^\d+(?:\.\d+)+(?![a-z])|^thanks\b|\bfix$|\b[\w-]+\.(?:ru|com|net|org)\b|[™®©]", re.I)
_NO_LETTER = re.compile(r'^[\W\d_]*$')
_WHOLE = re.compile(r'pre[- ]?installed', re.I)   # a line of the release's page: none of its parts is a genre

# Names that mean the same, by the name kept. The name kept is the one the catalogue's reference (IGDB) uses.
_SAME = {
    'Role-playing (RPG)': ('rpg', 'role-playing', 'role playing', 'roleplaying'),
    'JRPG': ('jprg',),
    'Simulator': ('simulation', 'simulators', 'simulations'),
    'Sport': ('sports',),
    'Shooter': ('shooters',),
    'Adventure': ('adventures', 'adventure game', 'adventure games'),
    'Action': ('action game', 'action games'),
    'Puzzle': ('puzzles',),
    'Platform': ('platformer', 'platformers'),
    'Tactical': ('tactics',),
    'First person': ('first-person', '1st person', '1st-person'),
    'Third person': ('third-person', '3rd person', '3rd-person', '3st person', 'third peron', 'third person view'),
    'Side view': ('side', 'side scroller', 'side-scroller', 'side scrolling', 'side-scrolling'),
    'Open world': (),
    'Turn-based': (),
    'Turn-based strategy (TBS)': ('turn-based strategy', 'strategy (tbs)', 'tbs'),
    'Real Time Strategy (RTS)': ('rts', 'strategy (rts)', 'real-time strategy', 'real time strategy'),
    "Hack and slash/Beat 'em up": ('hack and slash', "beat 'em up", 'beat ’em up', 'hack and slash/beat ’em up'),
    'Point-and-click': ('point & click', 'point and click', 'point-and-click adventure'),
    'Visual Novel': (),
    'Single player': ('singleplayer', 'single-player'),
    'Multiplayer': (),
    'Co-operative': ('co-op', 'coop', 'cooperative'),
    'Science fiction': ('sci-fi', 'scifi'),
    'Card game': (),
    'Tower defense': (),
    'Free to Play': (),
    'VR': ('virtual reality',),
    'Roguelite': ('rogue-lite',),
    'Dating sim': (),
    "Shoot 'em up": ('shoot ’em up',),
    'Grand strategy': (),
    'Zombies': ('zombie',),
    'Post-apocalyptic': ('post-apocalypse',),
    'Top-down': ('top view', 'top down'),
}
_NAME = {same.casefold(): kept for kept, others in _SAME.items() for same in (kept, *others)}
_UPPER = {'rpg', 'jrpg', 'rts', 'tbs', 'fps', 'tps', 'mmo', 'mmorpg', 'moba', 'ccg', 'pvp', 'pve', 'qte', 'nsfw', 'vr', 'ar', '2d', '3d', '4x', 'atv', 'ai', 'dlc'}


def _one(text: str) -> str:
    text = _GLUED.sub('', ' '.join(text.split())).strip(' *,;:·-–—/')
    if text.count('(') != text.count(')'):                      # « Action (Tactical », « Shooter) »: half of a pair
        text = text.split('(')[0].strip() if text.count('(') > text.count(')') else text.replace(')', '').strip()
    if not text or len(text) > LIMIT or text.endswith('.') or _NO_LETTER.match(text) or _NOT.search(text):
        return ''
    if len(text) < 3 and text.casefold() not in _SHORT:
        return ''
    return _NAME.get(text.casefold()) or (text[:1].upper() + text[1:] if text == text.lower() else text)


def genre(value: Any) -> str:
    """The genre a value names, or '' when it names none."""
    return _one(value) if isinstance(value, str) else ''


def genres(values: Any, limit: int = 64) -> list[str]:
    """The genres among the values, each once, in the order given. « A – B – C » is three of them."""
    if isinstance(values, str):
        values = [values]
    out: list[str] = []
    seen: set[str] = set()
    for value in values if isinstance(values, (list, tuple)) else ():
        if isinstance(value, dict):
            value = value.get('name')
        if not isinstance(value, str):
            continue
        if _WHOLE.search(value):                               # « (Oculus, Valve Index) – Full Version Pre-Installed Game »
            continue
        for part in re.split(r'\s+[–—]\s+', value):
            name = _one(part)
            if name and name.casefold() not in seen:
                seen.add(name.casefold()); out.append(name)
                if len(out) >= limit:
                    return out
    return out


def shown(folded: str) -> str:
    """How a genre known only in lower case is written: its kept name, else its own with its initial and its initials."""
    kept = _NAME.get(str(folded or '').casefold())
    if kept:
        return kept
    words = re.split(r'(\W+)', str(folded or ''))
    text = ''.join(word.upper() if word.casefold() in _UPPER else word for word in words)
    return text[:1].upper() + text[1:]

