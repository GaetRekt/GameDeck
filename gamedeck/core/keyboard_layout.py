"""A Steam Input layout for the games that only read the keyboard's arrows and Z/X/C (Undertale and the like).

Steam ships no template for them: its only keyboard one, « Clavier (ZQSD) et souris », sends WASD and Space, which
Undertale ignores (A → Z would have to be bound by hand). GameDeck derives one from Steam's own
`controller_<family>_wasd.vdf`, read where Steam keeps it, with only its bindings changed: both sticks' and the d-pad's
directions become the arrows, A → Z (confirm), B → X (cancel), X and Y → C (menu); Start keeps Escape. The result is
written next to Steam's templates under GameDeck's own name, like other tools add theirs; nothing of Steam's is changed.
"""
import re
from pathlib import Path

FAMILIES = ('xbox360', 'xboxone', 'neptune', 'ps4', 'ps5', 'generic')
NAME = 'gamedeck_keyboard_arrows_{family}.vdf'
TITLE_FR, TITLE_EN = 'GameDeck : flèches et Z/X/C', 'GameDeck: arrows and Z/X/C'
KEYS = (('key_press SPACE, Jump', 'key_press Z, Z'), ('key_press E, Use', 'key_press X, X'), ('key_press R, Reload', 'key_press C, C'),
        ('key_press F, Flashlight', 'key_press C, C'), ('key_press W, Move Forward', 'key_press UP_ARROW, Up'),
        ('key_press S, Move Back', 'key_press DOWN_ARROW, Down'), ('key_press D, Move Right', 'key_press RIGHT_ARROW, Right'),
        ('key_press A, Move Left', 'key_press LEFT_ARROW, Left'), ('key_press 1, Weapon 1', 'key_press UP_ARROW, Up'),
        ('key_press 3, Weapon 3', 'key_press DOWN_ARROW, Down'), ('key_press 2, Weapon 2', 'key_press RIGHT_ARROW, Right'),
        ('key_press 4, Weapon 4', 'key_press LEFT_ARROW, Left'), ('key_press 1', 'key_press UP_ARROW, Up'),
        ('key_press 3', 'key_press DOWN_ARROW, Down'), ('key_press 2', 'key_press RIGHT_ARROW, Right'), ('key_press 4', 'key_press LEFT_ARROW, Left'))


def derive(text):
    """Steam's WASD template with the arrows and Z/X/C; None when it is not the template expected (a Steam update)."""
    if '"controller_mappings"' not in text or 'key_press SPACE, Jump' not in text or 'key_press W, Move Forward' not in text:
        return None
    out = text
    for old, new in KEYS:
        out = out.replace('"binding"\t\t"' + old + '"', '"binding"\t\t"' + new + '"', 1 if old == 'key_press E, Use' else -1)
    out = re.sub(r'"title"\t\t"Keyboard \(WASD\) and Mouse"', '"title"\t\t"' + TITLE_EN + '"', out)
    out = re.sub(r'"title"\t\t"Clavier \(ZQSD\) et souris"', '"title"\t\t"' + TITLE_FR + '"', out)
    return out.replace('"game" "WASD with Mouse"', '"game" "GameDeck arrows"', 1)


def roots(home):
    return [Path(home) / '.local/share/Steam/controller_base/templates', Path(home) / '.steam/steam/controller_base/templates']


def ensure(home, family, user=None):
    """`template://gamedeck_keyboard_arrows_<family>.vdf`, written beside Steam's templates when it is missing or stale."""
    if family not in FAMILIES:
        raise ValueError('family')
    from .user_io import safe_atomic_write, safe_read_bytes
    for folder in roots(home):
        source = folder / ('controller_' + family + '_wasd.vdf')
        if not source.is_file():
            continue
        derived = derive(safe_read_bytes(source, max_bytes=1024 * 1024).decode('utf-8-sig', 'replace'))
        if derived is None:
            return {'ok': False, 'error': 'template'}
        target = folder / NAME.format(family=family)
        try:
            current = safe_read_bytes(target, max_bytes=1024 * 1024).decode('utf-8', 'replace') if target.exists() else None
        except (OSError, ValueError):
            current = None
        if current != derived:
            safe_atomic_write(target, derived.encode('utf-8'), 0o644, ctx=user)
        return {'ok': True, 'template': 'template://' + NAME.format(family=family)}
    return {'ok': False, 'error': 'steam'}
