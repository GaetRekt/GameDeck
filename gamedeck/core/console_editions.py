"""Console editions shipped with an emulator: ROMDeck's games, not GameDeck's.

Some repacks put a console game and its emulator in one Windows setup — « Super Mario Odyssey – v1.3.0 + Yuzu Emu
for PC », « Armored Core 4 (+Xenia) ». GameSourceHub refuses them to GameDeck (« absent de sa découverte »), yet the
local catalogue still showed them in the Store with an « Installer avec GameDeck » button that could only fail
(143 such games out of 15 940).

The release title is the only sure sign. A game's platforms come from its identity, not from the release, and say
« PlayStation 3 » for real PC ports too (Resonance of Fate 4K/HD Edition), so they are not used here. The emulator
must appear after the game's name (inside brackets or after a « + »), so « Xenia's Ark » stays a PC game, and a
Steam emulator (« Goldberg Steam Emu ») is not a console one.
"""
from __future__ import annotations

import re

# Part of the name of the Store's filter table: a change of the rule below builds that table again.
RULE_REVISION = 2
_EMULATOR = re.compile(
    r'\b(?:yuzu|ryujinx|suyu|sudachi|torzu|citron|rpcs3|shadps4|cemu|xenia|citra|lime3ds|pcsx2|ppsspp|vita3k'
    r'|duckstation|xemu|redream|flycast)\b|\b(?:switch(?:\s*2)?|eden|dolphin)\s+emu(?:lators?|s)?\b', re.I)
_TAIL = re.compile(r'[(\[+]')


def console_bundle(source) -> bool:
    """True for a release that is a console game packed with its emulator."""
    if not isinstance(source, dict):
        return False
    for field in ('release_title', 'title'):
        text = str(source.get(field) or '')
        start = _TAIL.search(text)
        if start and _EMULATOR.search(text, start.start()):
            return True
    return False


def console_only(game) -> bool:
    """A game the GameDeck Store must not offer: every release is a console bundle, and nothing is installed.
    An installed game keeps its card whatever it is: the library must find it."""
    if not isinstance(game, dict) or game.get('installed'):
        return False
    raw = game.get('sources')
    sources = [s for s in raw if isinstance(s, dict)] if isinstance(raw, list) else []   # old catalogues hold anything
    return bool(sources) and all(console_bundle(s) for s in sources)
