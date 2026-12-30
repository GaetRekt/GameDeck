"""Three answers to « what is installed » disagreed on the test
console — catalog.json 22, library.json 19, games.json 76. The library (``library.json``) is the one GameDeck keeps of
what it installed and checks on disk. The catalogue's file is a cache: every reading of it applies what the library says
(``with_library``) and it is not rewritten for that alone (100+ MiB) — GameDeck served 19 « installed », as the
library, on the console.

``games.json`` (with ``known-installs.json`` and ``config.json``) in Decky's data folder of GameDeck is no file of this
GameDeck: a scan of ~/Games by an earlier generation (« offers », « installations », Hydra), last written, read by nothing. It is set aside once, renamed in place (same owner, nothing deleted): no reader can take it
for the truth again."""
import json
from pathlib import Path

SUFFIX = '.retired-rc880'


def _legacy(path: Path) -> bool:
    try:
        if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
            return False
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, UnicodeDecodeError):
        return False
    if path.name == 'games.json':
        return isinstance(data, list) and bool(data) and all(isinstance(x, dict) and 'offers' in x and 'installations' in x for x in data[:50])
    if path.name == 'known-installs.json':
        return isinstance(data, list) and all(isinstance(x, str) and x.startswith('game:') for x in data[:50])
    return isinstance(data, dict) and 'hydra_command' in data and 'game_paths' in data


def retire(runtime_dir) -> list:
    """Renames the earlier generation's files of ``runtime_dir``; returns their names. Never raises."""
    done = []
    try:
        folder = Path(runtime_dir)
        if not _legacy(folder / 'games.json'):
            return done
        for name in ('games.json', 'known-installs.json', 'config.json'):
            path = folder / name
            if _legacy(path) and not (folder / (name + SUFFIX)).exists():
                path.rename(folder / (name + SUFFIX))
                done.append(name)
    except OSError:
        pass
    return done
