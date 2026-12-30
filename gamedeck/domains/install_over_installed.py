"""What a chosen package may not be installed over.

Two refusals, said before anything is downloaded.

A package that needs the game — an update, a DLC — is refused when the game is not installed.

A whole game of another release is refused when the game is installed. Seen on a console:
Lethal Company v81 asked through `install_catalog` while v68 was installed left two folders on the
disk, and a catalogue row that named the installed game of v68 with the folder and the source of v81. The game's own
sheet never asks that — it updates — so only a direct call met it. « Mettre à jour » replaces the files and keeps the
game's identity, its Proton prefix and its saves; that is where the answer sends.
"""
from ..core.i18n import tr

WHOLE_KIND, WHOLE_PACKAGE = ('full', 'unknown', ''), ('full_game', 'unknown', '')


def brings_the_game(selected):
    """The package is the whole game: not an update, a hotfix or a DLC, and it needs nothing installed. A package
    that does not say what it is counts as the whole game — read on a console: the torrent
    of Lethal Company v68 says « unknown » for both, and it is the game."""
    if not isinstance(selected, dict) or selected.get('requires_existing_game') is True or selected.get('requires_base_game') is True:
        return False
    return str(selected.get('content_kind') or '') in WHOLE_KIND and str(selected.get('package_type') or '') in WHOLE_PACKAGE


def installed_release(app, entry):
    """(release id, version) of the game installed for this catalogue entry, or ('', '') when none is."""
    if not isinstance(entry, dict) or not entry.get('installed') or not entry.get('installed_game_id'):
        return '', ''
    try:
        game = app.library.get(entry.get('installed_game_id'))
    except Exception:
        game = None
    if not isinstance(game, dict):
        return '', ''
    release = str(game.get('catalog_source_id') or entry.get('installed_source_id') or '')
    return release, str(game.get('version') or entry.get('installed_version') or '')


def package_refusal(app, entry, src, selected):
    """The refusal to give for this package, or None when it may be installed."""
    entry = entry if isinstance(entry, dict) else {}
    if not isinstance(selected, dict):
        return None
    if selected.get('requires_existing_game') is True and not entry.get('installed_game_id'):
        return {'ok': False, 'error': tr('Ce paquet s’installe sur le jeu déjà installé. Choisir un paquet « Jeu complet » ou installer d’abord le jeu de base.', 'This package installs over the game already installed. Choose a “Full game” package or install the base game first.'),
                'package_requires_existing_game': True}
    if not brings_the_game(selected):
        return None
    release, version = installed_release(app, entry)
    asked = {str((src or {}).get('id') or ''), *(str(alias) for alias in ((src or {}).get('alias_source_ids') or []))} if isinstance(src, dict) else set()
    if not release or release in asked:
        return None         # nothing installed, or this very release again: its own folder and its own row
    said = f' (version {version[:40]})' if version else ''
    return {'ok': False, 'already_installed': True, 'installed_version': version[:80],
            'error': tr(f'Ce jeu est déjà installé ici{said}. Pour passer à une autre version, utiliser « Mettre à jour » sur sa fiche : elle remplace les fichiers et garde '
                     'les sauvegardes. Pour repartir de zéro, le désinstaller d’abord.', f'This game is already installed here{said}. To switch to another version, use “Update” on its page: it replaces the files and keeps '
                     'your saves. To start from scratch, uninstall it first.')}
