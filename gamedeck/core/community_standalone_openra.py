"""OpenRA's own steps: its support folder inside the private space, and the settings it starts with.

Field names read in OpenRA.Game/Settings.cs of release-20250330 (unknown fields are ignored by the game, a file it
saves keeps them). `settings.yaml` is MiniYaml: a section per line, its fields indented by one tab. GameDeck only adds
a field the file does not have: what the player changed in the game is never written over.
"""
import re
from pathlib import Path

from .managed_runtime_tree import ensure_dir
from .user_io import safe_atomic_write, safe_read_bytes

# Edge scrolling took the pointer away while placing a building with the stick; the introduction and
# system-information prompts are answered: nothing is sent; the player's name is GameDeck's.
WANTED = (('Game', 'ViewportEdgeScroll', 'False'), ('Game', 'IntroductionPromptVersion', '1'),
          ('Debug', 'SendSystemInformation', 'False'), ('Debug', 'SystemInformationVersionPrompt', '6'))


def player(name):
    """A name MiniYaml keeps on one line: printable, without « : » nor « # », sixteen characters at most."""
    text = ''.join(ch for ch in (name if isinstance(name, str) else '') if ch.isprintable() and ch not in ':#').strip()
    return text[:16].strip()


def merge(text, wanted):
    """`text` with each (section, field, value) of `wanted` that it lacks; nothing it has is changed."""
    lines = text.split('\n') if text else []
    if lines and lines[-1] == '':
        lines.pop()
    for section, field, value in wanted:
        head = next((i for i, line in enumerate(lines) if re.fullmatch(re.escape(section) + r':\s*', line)), None)
        if head is None:
            lines += [section + ':', '\t' + field + ': ' + value]
            continue
        end = head + 1
        while end < len(lines) and (lines[end].startswith('\t') or not lines[end].strip()):
            end += 1
        if any(re.match('\t' + re.escape(field) + r':', line) for line in lines[head + 1:end]):
            continue
        last = max((i for i in range(head, end) if lines[i].strip()), default=head)
        lines.insert(last + 1, '\t' + field + ': ' + value)
    return '\n'.join(lines) + '\n'


def prepare(manager, space, name='', recipe=None):
    """The support folder and its settings, before the first launch and again at each installation (merge only)."""
    support = Path(space) / 'support'
    ensure_dir(manager, support)
    path = support / 'settings.yaml'
    try:
        current = safe_read_bytes(path, ctx=manager.user, max_bytes=1024 * 1024).decode('utf-8', 'replace') if path.exists() else ''
    except (OSError, ValueError):
        return False   # unreadable: the game's own file is left as it is
    wanted = WANTED + ((('Player', 'Name', player(name)),) if player(name) else ())
    fresh = merge(current, wanted)
    if fresh != current:
        safe_atomic_write(path, fresh.encode('utf-8'), 0o644, ctx=manager.user)
    return True


def arguments(space, recipe, fuse):
    """The AppImage, its support folder in the space; without FUSE the AppImage runs extracted."""
    return [str(Path(space) / recipe['file']), *(() if fuse else ('--appimage-extract-and-run',)),
            'Engine.SupportDir=' + str(Path(space) / 'support')]
