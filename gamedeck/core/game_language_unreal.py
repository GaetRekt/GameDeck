"""Language of an Unreal Engine game that has no emulator settings file: given at launch as `-culture=`.

Borderlands 3 (FitGirl) holds only its executable — no settings file GameDeck could rewrite — and started in English. Launched with `-culture=fr`, it is in French. Unreal Engine reads that argument itself; the
language chosen is kept in the game's entry (`unreal_language`) and written into its launcher, which already passes
Steam's own launch options after it.
"""
import os
from pathlib import Path

# Unreal culture codes for the Steam language names of game_language.NAMES.
CULTURES = {'english': 'en', 'french': 'fr', 'german': 'de', 'spanish': 'es', 'latam': 'es-MX', 'italian': 'it', 'portuguese': 'pt-PT',
            'brazilian': 'pt-BR', 'russian': 'ru', 'polish': 'pl', 'dutch': 'nl', 'japanese': 'ja', 'koreana': 'ko', 'schinese': 'zh-Hans',
            'tchinese': 'zh-Hant', 'turkish': 'tr', 'czech': 'cs', 'hungarian': 'hu', 'swedish': 'sv', 'danish': 'da', 'norwegian': 'nb',
            'finnish': 'fi', 'ukrainian': 'uk', 'romanian': 'ro', 'greek': 'el', 'arabic': 'ar', 'thai': 'th', 'bulgarian': 'bg',
            'vietnamese': 'vi', 'indonesian': 'id'}


def unreal_project(root):
    """The project folder of an Unreal Engine game installed in `root` (beside `Engine`, with `Binaries/Win64` and
    `Content/Paks`), or None. Only that layout: a game is never guessed to be Unreal from its name."""
    root = Path(root)
    try:
        engine = root / 'Engine'
        if engine.is_symlink() or not engine.is_dir():
            return None
        for name in sorted(os.listdir(root))[:64]:
            project = root / name
            if name == 'Engine' or project.is_symlink() or not project.is_dir():
                continue
            binaries, paks = project / 'Binaries' / 'Win64', project / 'Content' / 'Paks'
            if binaries.is_dir() and not binaries.is_symlink() and paks.is_dir() and not paks.is_symlink():
                return name
    except OSError:
        return None
    return None


def culture_arguments(game):
    """`('-culture=fr',)` for a game whose Unreal language GameDeck set, else ()."""
    language = game.get('unreal_language') if isinstance(game, dict) else None
    return (f'-culture={CULTURES[language]}',) if isinstance(language, str) and language in CULTURES else ()
