"""One recent GE-Proton recommended, proposed game by game, with a way back.

A game installed through Proton keeps in its entry the tool it was installed with (`compat_tool`); a GE-Proton installed
later does not move it, so a game installed under GE-Proton11-12 still starts with it once 11-19 is there. Nothing is
moved for every game at once: the game's page proposes the newest GE-Proton installed when the game's own tool is an
older GE-Proton, a tool whose folder is gone, or a build of no family GameDeck knows. The tool it had is kept beside it
(`compat_tool_before`), so the page can put it back, game by game, as long as that tool is still installed.

Not proposed to a game started natively or by UMU, to a game that needs a Proton of generation 10 (its multiplayer fix or
.NET Framework, see `proton_generation`), nor when that GE-Proton already failed to start the game. Nothing is removed:
the other tools stay installed and stay choosable.
"""
import os
import re
from pathlib import Path

from .proton_generation import _head, family, memory, name_of, needs_generation_10

_GE = re.compile(r'GE-Proton(\d{1,2})-(\d{1,3})(?!\d)', re.I)
_KNOWN_OTHER = ('proton - experimental', 'proton-cachyos', 'proton ')


def ge_version(tool):
    """(11, 19) for GE-Proton11-19, from the folder's name, else its `version` file (a « Proton-GE-Latest » folder says
    which build it is there); () when it is not a GE-Proton."""
    tool = tool if isinstance(tool, dict) else {}
    for text in (name_of(tool), _head(Path(str(tool.get('path') or '')) / 'version', 200).decode('utf-8', 'replace')):
        found = _GE.search(text or '')
        if found:
            return int(found.group(1)), int(found.group(2))
    return ()


def known(tool):
    """A family GameDeck knows: GE-Proton, UMU-Proton, Steam's own Proton builds, CachyOS's packaged Proton."""
    name = name_of(tool).casefold()
    return bool(ge_version(tool)) or family(tool) in ('ge', 'umu', 'valve') or name.startswith(_KNOWN_OTHER)


def recommended(tools):
    """The newest GE-Proton installed, or None. Between two folders of the same build, the one that names its version."""
    rows = [(ge_version(tool), bool(_GE.search(name_of(tool))), -index, tool) for index, tool in enumerate(tools or [])]
    rows = [row for row in rows if row[0]]
    return max(rows, key=lambda row: row[:3])[-1] if rows else None


def _same(a, b):
    try:
        return bool(a) and bool(b) and os.path.realpath(str(a)) == os.path.realpath(str(b))
    except (OSError, ValueError):
        return False


def _installed(tools, path):
    return next((tool for tool in tools or [] if _same(tool.get('path'), path)), None)


def _label(tools, path):
    tool = _installed(tools, path)
    return name_of(tool) if tool else Path(str(path or '')).name


def choice(game, tools):
    """What the game's page says about its Proton:

    ``{'current', 'recommended', 'reason', 'back'}`` — ``reason`` is « older », « missing » or « unknown » when the
    newest GE-Proton is proposed, '' otherwise; ``back`` names the tool the game had before it was moved here, when
    that tool is still installed. None for a game that is not started by Proton or has no tool of its own."""
    game = game if isinstance(game, dict) else {}
    chosen = str(game.get('compat_tool') or '')
    if game.get('runner') != 'proton' or not chosen:
        return None
    best = recommended(tools)
    current = _installed(tools, chosen)
    before = str(game.get('compat_tool_before') or '')
    out = {'current': _label(tools, chosen), 'current_path': chosen, 'recommended': name_of(best) if best else '',
           'recommended_path': str(best.get('path') or '') if best else '', 'reason': '',
           'back': _label(tools, before) if before and _installed(tools, before) and not _same(before, chosen) else '',
           'back_path': before if before and _installed(tools, before) and not _same(before, chosen) else ''}
    if not best or (current is not None and _same(current.get('path'), best.get('path'))):
        return out
    if current is None:
        reason = 'missing'
    elif ge_version(current):
        reason = 'older' if ge_version(current) < ge_version(best) else ''
    else:
        reason = '' if known(current) else 'unknown'
    if not reason or name_of(best) in memory(game)['failed'] or needs_generation_10(game):
        return out
    out.update(reason=reason, back='', back_path='')   # one way at a time: the proposal, or the way back
    return out


def patch_for(game, tools, which):
    """The entry's change for « recommended » (the newest GE-Proton, the tool it had kept to go back to) or « back »
    (the tool it had, when still installed; the newest is then proposed again, as before the move); None when that
    choice is not open for this game."""
    said = choice(game, tools)
    if not said:
        return None
    if which == 'recommended' and said['reason']:
        return {'compat_tool': said['recommended_path'], 'compat_tool_before': said['current_path']}
    if which == 'back' and said['back_path']:
        return {'compat_tool': said['back_path'], 'compat_tool_before': ''}   # the way forward again is the proposal
    return None
