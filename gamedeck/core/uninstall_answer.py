"""What an uninstall answers about the files it left.

The entry of a game imported from a local folder was removed, its
3.5 GB folder stayed — GameDeck never owned it — and the answer was « ok » with no word. The answer now says so.
"""
from pathlib import Path
from .i18n import tr


def answer(game, kept):
    out = {'ok': True}
    if kept:
        out['kept_files'] = kept
        out['warning'] = tr('Fichiers conservés : dossier hors des racines gérées par le Catalogue', 'Files kept: folder outside the roots managed by the Catalog')
    elif (game or {}).get('source') == 'local' and not game.get('install_dir') and game.get('executable'):
        out.update(entry_only=True, kept_files=str(Path(str(game['executable'])).parent),
                   warning=tr('Jeu importé : son entrée est retirée du Catalogue, ses fichiers restent où ils étaient', 'Imported game: its entry is removed from the Catalog, its files stay where they were'))
    return out
