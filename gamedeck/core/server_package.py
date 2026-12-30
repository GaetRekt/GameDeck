"""A release that holds only the game's dedicated server, not the game.

The source « Conan Exiles (31012025) » installed, under the title
« Conan Exiles », a 4.3 GB folder ``Conan Exiles Dedicated Server`` whose only program is ``ConanSandboxServer.exe``.
It was registered as the game without a question, and the library marked it co-op like a game.

The analysis now says when every program of a release is a server (``server_only`` in its result): the player is
asked instead of the server being installed as the game, and the crash window says what it is.
"""
import re
from pathlib import Path
from .i18n import tr

PROGRAMS = {'windows-executable', 'native-executable', 'portable', 'script'}
_SERVER = re.compile(r'(?:dedicated|server|srcds|_ded$|^ded_)')
_FOLDER = re.compile(r'dedicated[ _.-]*server|^server$|^servers$')
HINT = ("Serveur dédié seulement : cette version ne contient que le serveur du jeu (programme « …Server »), pas le jeu "
        "lui-même. Pour jouer, choisir une autre version de la source.")
HINT_EN = ("Dedicated server only: this version holds only the game's server (program « …Server »), not the game "
           "itself. Choose another version from the source to play.")


def _server(relative):
    p = Path(str(relative or '').replace('\\', '/'))
    stem = p.stem.casefold()
    return bool(_SERVER.search(stem)) or any(_FOLDER.search(part.casefold()) for part in p.parts[:-1])


def server_only(rows):
    """True when the release has programs and every one of them is a server (by its name or its folder)."""
    programs = [row for row in rows or () if row.get('kind') in PROGRAMS]
    return bool(programs) and all(_server(row.get('relative') or row.get('name')) for row in programs)


def hint(game):
    """The crash window's sentence when the registered program is a dedicated server, '' otherwise."""
    game = game if isinstance(game, dict) else {}
    exe = str(game.get('executable') or '')
    return tr(HINT, HINT_EN) if exe and _server(exe) else ''


__all__ = ['HINT', 'hint', 'server_only']
