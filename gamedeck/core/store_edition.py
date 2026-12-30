"""A Microsoft Store (GDK/UWP) edition copied out of the Store is not a game Proton starts.

Torchlight III from an Online-Fix source turned out to be the
Microsoft Store build — ``Frontiers/Binaries/WinGDK/Frontiers-WinGDK-Shipping.exe`` beside ``MicrosoftGame.config``
and ``appxmanifest.xml``, no ``steam_api64.dll``, no ``OnlineFix.ini``. Started from its shortcut it ended after 20 s
with exit code 5 and the « arrêt anormal » window could only say that it stopped.

Such a build needs the Store's own services (licence, Xbox identity) and does not run outside it. The analysis marks
it (``store_edition`` in its result) and the crash window says what it is, so the player picks another edition of the
source instead of trying runners one after the other.

7 Days to Die from an Online-Fix source was marked too — a
``MicrosoftGame.Config`` left in the package, but the Steam build (``steam_api64.dll``, ``OnlineFix.ini``), and it
starts. That file alone now marks a Store build only when the game has neither a Steam API library nor an Online-Fix
file; a program in a WinGDK folder or an ``appxmanifest.xml`` still marks it whatever else is there.
"""
import os
from pathlib import Path
from .i18n import tr

MARKERS = ('microsoftgame.config', 'appxmanifest.xml')
STRONG = 'appxmanifest.xml'
STEAM_OR_FIX = frozenset(('steam_api.dll', 'steam_api64.dll', 'libsteam_api.so',
                          'onlinefix.ini', 'onlinefix.dll', 'onlinefix64.dll', 'onlinefix32.dll'))
WALK_FOLDERS = 4000   # the most folders read to find a Steam API beside a lone MicrosoftGame.config
GDK = 'microsoft-gdk'
HINT = ("Édition Microsoft Store (GDK) : le dossier du jeu contient MicrosoftGame.config ou un programme WinGDK, sans "
        "API Steam. Ces éditions ne démarrent que par le Microsoft Store et ne se lancent pas sous Proton telles quelles ; "
        "une autre édition de la source (Steam, GOG) est à préférer.")
HINT_EN = ("Microsoft Store edition (GDK): the game folder holds MicrosoftGame.config or a WinGDK program, without "
           "a Steam API. These editions start only through the Microsoft Store and do not run under Proton as they are; "
           "prefer another edition from the source (Steam, GOG).")


def marked(relative_paths):
    """True when the paths (relative, any separator) hold an ``appxmanifest.xml`` or a program in a WinGDK folder, or a
    ``MicrosoftGame.config`` with neither a Steam API library nor an Online-Fix file among them."""
    config = steam = False
    for rel in relative_paths:
        parts = [x.casefold() for x in str(rel).replace('\\', '/').split('/') if x]
        if not parts:
            continue
        if parts[-1] == STRONG or ('wingdk' in parts[:-1] and parts[-1].endswith('.exe')):
            return True
        config = config or parts[-1] == 'microsoftgame.config'
        steam = steam or parts[-1] in STEAM_OR_FIX
    return config and not steam


def steam_or_fix_in(folder, limit=WALK_FOLDERS):
    """True when a Steam API library or an Online-Fix file is somewhere under ``folder`` (bounded walk, no symlink)."""
    seen = 0
    for _here, _dirs, names in os.walk(folder):
        if any(name.casefold() in STEAM_OR_FIX for name in names):
            return True
        seen += 1
        if seen >= limit:
            break
    return False


def gdk_edition(executable, levels=4):
    """True when the program sits in a WinGDK folder, or an ``appxmanifest.xml`` — or a ``MicrosoftGame.config`` with no
    Steam API library nor Online-Fix file under its folder — is found in its folder or one of its parents."""
    raw = str(executable or '')
    if not raw:
        return False
    p = Path(raw)
    if 'wingdk' in [x.casefold() for x in p.parts[:-1]]:
        return True
    folder = p.parent
    for _ in range(levels):
        try:
            names = {child.name.casefold() for child in folder.iterdir() if child.is_file()}
        except OSError:
            names = set()
        if STRONG in names:
            return True
        if 'microsoftgame.config' in names and not steam_or_fix_in(folder):   # Beside a Steam API, a leftover
            return True
        if folder.parent == folder:
            break
        folder = folder.parent
    return False


def hint(game):
    """The crash window's sentence for a Store edition, '' otherwise (and for native games)."""
    game = game if isinstance(game, dict) else {}
    if str(game.get('runner') or '') == 'native':
        return ''
    return tr(HINT, HINT_EN) if gdk_edition(game.get('executable')) else ''


__all__ = ['GDK', 'HINT', 'MARKERS', 'STEAM_OR_FIX', 'gdk_edition', 'hint', 'marked', 'steam_or_fix_in']
