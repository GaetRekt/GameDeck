"""The program a game starts is gone, and its new one is in the game's own folder.

An update can bring a new copy of a game under another folder, or the player can tidy the old one away: when the program
the game starts is not there any more, the one copy of the same name in the game's folder is offered. A program that is
there is left alone, whatever it starts in its turn. No file of a game is written, moved or removed here. One copy only
is offered: with several, or with another name, the player chooses.
"""
from pathlib import Path

from .i18n import tr


def moved_program(app, catalog_id):
    """What « Utiliser le nouveau programme » would start: {'ok', 'path', 'relative'}; path '' when nothing sure is there."""
    from .executable_recovery import _game_for_catalog, _root, executable_recovery_candidates
    _, game = _game_for_catalog(app, catalog_id)
    if not game:
        return {'ok': False, 'error': tr('Jeu installé introuvable', 'Installed game not found')}
    root, none = _root(game), {'ok': True, 'path': '', 'relative': ''}
    if root is None or not game.get('executable') or Path(str(game['executable'])).is_file():
        return none
    offered = [Path(r['path']) for r in executable_recovery_candidates(app, catalog_id).get('candidates') or []]
    rows = [p for p in offered if p.name.casefold() == Path(str(game['executable'])).name.casefold()]   # another name: the player's choice
    if len(rows) != 1:
        return none
    return {'ok': True, 'path': str(rows[0]), 'relative': str(rows[0].relative_to(root))}


def use_moved_program(app, catalog_id):
    """Starts the new copy from now on. A Steam shortcut's own target is changed by the page (`requires_steam_update`)."""
    from .executable_recovery import set_executable_recovery
    found = moved_program(app, catalog_id)
    if not found.get('ok'):
        return found
    if not found['path']:
        return {'ok': False, 'error': tr('Aucun nouveau programme sûr dans le dossier du jeu', 'No sure new program in the game folder')}
    return set_executable_recovery(app, catalog_id, found['path'])
