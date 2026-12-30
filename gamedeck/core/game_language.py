"""Language of an installed game, when it is set by a known Steam-emulator settings file.

Only one value is read and rewritten: the language line of files GameDeck recognises by exact
name, inside the game's own folder. Nothing is executed, no other line is touched, and a game
without such a file is reported as unsupported rather than guessed.
"""
import os
import re
from pathlib import Path

from .game_language_unreal import unreal_project
from .user_io import safe_atomic_write, safe_read_bytes
from .i18n import tr

# Steam API language names: the vocabulary these files share.
LANGUAGES = (('english', 'English'), ('french', 'Français'), ('german', 'Deutsch'), ('spanish', 'Español (España)'),
             ('latam', 'Español (Latinoamérica)'), ('italian', 'Italiano'), ('portuguese', 'Português'),
             ('brazilian', 'Português (Brasil)'), ('russian', 'Русский'), ('polish', 'Polski'), ('dutch', 'Nederlands'),
             ('japanese', '日本語'), ('koreana', '한국어'), ('schinese', '简体中文'), ('tchinese', '繁體中文'), ('turkish', 'Türkçe'),
             ('czech', 'Čeština'), ('hungarian', 'Magyar'), ('swedish', 'Svenska'), ('danish', 'Dansk'), ('norwegian', 'Norsk'),
             ('finnish', 'Suomi'), ('ukrainian', 'Українська'), ('romanian', 'Română'), ('greek', 'Ελληνικά'), ('arabic', 'العربية'),
             ('thai', 'ไทย'), ('bulgarian', 'Български'), ('vietnamese', 'Tiếng Việt'), ('indonesian', 'Bahasa Indonesia'))
NAMES = dict(LANGUAGES)
# file name (lower case) -> (required parent folder or None, value vocabulary, may the line be shipped commented out)
FILES = {'steam_emu.ini': (None, 'steam', False), 'steam_api.ini': (None, 'steam', False), 'onlinefix.ini': (None, 'steam', True),
         'configs.user.ini': ('steam_settings', 'steam', False), 'upc_r2.ini': (None, 'locale-', False), 'cpy.ini': (None, 'locale_', False)}
# Locale spellings used by the Ubisoft-connect and CPY emulators (« en-US », « en_US ») for the same Steam languages.
LOCALES = {'english': 'en-US', 'french': 'fr-FR', 'german': 'de-DE', 'spanish': 'es-ES', 'latam': 'es-MX', 'italian': 'it-IT', 'portuguese': 'pt-PT',
           'brazilian': 'pt-BR', 'russian': 'ru-RU', 'polish': 'pl-PL', 'dutch': 'nl-NL', 'japanese': 'ja-JP', 'koreana': 'ko-KR', 'schinese': 'zh-CN',
           'tchinese': 'zh-TW', 'turkish': 'tr-TR', 'czech': 'cs-CZ', 'hungarian': 'hu-HU', 'swedish': 'sv-SE', 'danish': 'da-DK', 'norwegian': 'no-NO',
           'finnish': 'fi-FI', 'ukrainian': 'uk-UA', 'romanian': 'ro-RO', 'greek': 'el-GR', 'arabic': 'ar-SA', 'thai': 'th-TH', 'bulgarian': 'bg-BG',
           'vietnamese': 'vi-VN', 'indonesian': 'id-ID'}
FROM_LOCALE = {value.lower(): key for key, value in LOCALES.items()} | {'en-gb': 'english', 'nb-no': 'norwegian', 'es-419': 'latam'}
# Alternative crack sets, redistributables and launcher runtimes shipped beside the game are not the settings in use.
SKIP = {'nodvd', 'cracks', '_redist', '_commonredist', 'redist', '__installer', '_language switcher', '_crack', '_original',
        'prefixes', 'protons', 'pfx', 'drive_c', 'jre', 'compatdata', 'steamapps'}
# Some repacks ship one folder per language holding the few small files that select it (a console: Black Ops II,
# « _Language Switcher/French/localization*.txt »). Choosing a language copies that folder's files over the game's.
SWITCHER = '_language switcher'
SWITCH_FILE, SWITCH_FILES = 64 * 1024, 16
LINE = re.compile(rb'^([ \t]*)([#;][ \t]*)?(language[ \t]*=[ \t]*)([A-Za-z_-]{2,24})([ \t]*)(\r?)$', re.I | re.M)
MAX_FILE, MAX_ENTRIES, MAX_DEPTH, MAX_FILES = 256 * 1024, 40000, 5, 12


def _files(root):
    found, seen, base_depth = [], 0, len(Path(root).parts)
    for base, dirs, names in os.walk(root, followlinks=False):
        depth = len(Path(base).parts) - base_depth
        dirs[:] = [] if depth >= MAX_DEPTH else sorted(d for d in dirs if d.casefold() not in SKIP)
        seen += len(dirs) + len(names)
        if seen > MAX_ENTRIES:
            break
        for name in sorted(names):
            spec = FILES.get(name.casefold())
            if spec is None or (spec[0] and Path(base).name.casefold() != spec[0]):
                continue
            path = Path(base) / name
            if path.is_symlink() or not path.is_file():
                continue
            found.append(path)
            if len(found) >= MAX_FILES:
                return found
    return found


def _value(path, raw):
    """Steam language id for the value written in this file's own vocabulary, or None."""
    text, vocabulary = raw.decode('ascii').lower(), FILES[path.name.casefold()][1]
    return (text if text in NAMES else None) if vocabulary == 'steam' else FROM_LOCALE.get(text.replace('_', '-'))


def _spelling(path, language):
    vocabulary = FILES[path.name.casefold()][1]
    return language if vocabulary == 'steam' else LOCALES[language].replace('-', vocabulary[-1])


def _read(path, ctx):
    """(file bytes, the one language line as a match, its Steam language or '' when shipped commented out) or (None, None, None)."""
    try:
        data = safe_read_bytes(path, ctx=ctx, max_bytes=MAX_FILE)
    except (OSError, ValueError):
        return None, None, None
    matches = list(LINE.finditer(data))
    active = [m for m in matches if not m.group(2)]
    # Exactly one active language line; or, where the emulator ships it commented out, exactly one such line and no active one.
    if len(active) == 1:
        value = _value(path, active[0].group(4))
        return (data, active[0], value) if value else (None, None, None)
    if not active and len(matches) == 1 and FILES[path.name.casefold()][2] and _value(path, matches[0].group(4)):
        return data, matches[0], ''
    return None, None, None


def _supported(files):
    """Languages the game itself declares beside a settings file (Goldberg list, Ubisoft-emulator comment), or None."""
    for path, data in files:
        name = path.name.casefold()
        listing = path.parent / 'supported_languages.txt'
        rows = []
        if name == 'configs.user.ini' and listing.is_file() and not listing.is_symlink():
            try:
                rows = [line.strip().lower() for line in listing.read_text('utf-8', 'ignore').splitlines()[:64]]
            except OSError:
                rows = []
            rows = [row for row in rows if row in NAMES]
        elif name == 'upc_r2.ini':
            block = re.search(rb'^[;#][ \t]*valid languages:[ \t]*\r?\n((?:[;#][^\r\n]*\r?\n){1,8})', data, re.I | re.M)
            tokens = re.findall(rb'[A-Za-z]{2}-[A-Za-z]{2}', block.group(1)) if block else []
            rows = sorted({FROM_LOCALE[t.decode().lower()] for t in tokens if t.decode().lower() in FROM_LOCALE})
        if rows:
            return rows
    return None


def _switcher(root):
    """{language id: [(source file, target file in the game root)]} for a recognised per-language folder set."""
    base = next((root / name for name in sorted(os.listdir(root)) if name.casefold() == SWITCHER), None)
    if base is None or base.is_symlink() or not base.is_dir():
        return {}
    found = {}
    for folder in sorted(os.listdir(base))[:48]:
        source = base / folder
        if folder.casefold() not in NAMES or source.is_symlink() or not source.is_dir():
            continue
        names = sorted(os.listdir(source))
        pairs = [(source / name, root / name) for name in names]
        # Flat folder of small regular files that all replace an existing regular file of the game: anything else is not this format.
        if not 0 < len(pairs) <= SWITCH_FILES or any(a.is_symlink() or not a.is_file() or a.stat().st_size > SWITCH_FILE or b.is_symlink() or not b.is_file() for a, b in pairs):
            continue
        found[folder.casefold()] = pairs
    return found


def _switched(pairs):
    try:
        return all(a.read_bytes() == b.read_bytes() for a, b in pairs)
    except OSError:
        return False


def _cod(root):
    """(localization.txt, current language, complete languages) for the Call of Duty engine layout, or None.

    The first line of localization.txt names the language; a language is complete only when the game holds
    its `zone/<language>` folder and its `main/localized_<language>_*` archives, where the game uses each."""
    path = root / 'localization.txt'
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > SWITCH_FILE * 4:
            return None
        current = path.read_bytes().split(b'\n', 1)[0].strip().decode('ascii', 'ignore').lower()
        zone = {d.casefold() for d in os.listdir(root / 'zone') if (root / 'zone' / d).is_dir()} & set(NAMES) if (root / 'zone').is_dir() else set()
        main = {m.group(1).lower() for m in (re.match(r'localized_([a-z]+)_', n, re.I) for n in os.listdir(root / 'main')) if m} & set(NAMES) if (root / 'main').is_dir() else set()
    except OSError:
        return None
    if current not in NAMES or not (zone or main):
        return None
    return path, current, sorted(zone & main if zone and main else zone or main)


def _language_folders(root):
    """Call of Duty: Advanced Warfare (DODI) keeps its voices and videos in one folder per language at its root
    (`english/*.bik`). Its settings file said French; only `english` was installed, and the game stayed in English
    . The languages that have such a folder, or an empty set."""
    found = set()
    try:
        for name in os.listdir(root):
            folder = root / name
            if name.casefold() not in NAMES or name != name.casefold() or folder.is_symlink() or not folder.is_dir():
                continue
            if any(entry.lower().endswith(('.ff', '.bik', '.pak')) for entry in os.listdir(folder)[:4000]):
                found.add(name)
    except OSError:
        return set()
    return found


def _root(game):
    root = game.get('install_dir') if isinstance(game, dict) else None
    if not isinstance(root, str) or not root:
        raise ValueError(tr('Dossier du jeu introuvable', 'Game folder not found'))
    if game.get('steam_native_link'):
        raise ValueError(tr('Jeu Steam : sa langue se règle dans ses propriétés Steam', 'Steam game: its language is set in its Steam properties'))
    path = Path(root)
    if path.is_symlink() or not path.is_dir():
        raise ValueError(tr('Dossier du jeu introuvable', 'Game folder not found'))
    return path


def _survey(root, ctx):
    files = [(path, *_read(path, ctx)) for path in _files(root)]
    usable = [(path, data, match, value) for path, data, match, value in files if data is not None]
    switcher = _switcher(root)
    cod = None if switcher else _cod(root)
    folders = set() if switcher or cod else _language_folders(root)
    if folders:     # One folder per installed language: those are the game's languages, whatever an emulator file says.
        cod = (None, None, sorted(folders)) if len(folders) == 1 else cod
    allowed = sorted(switcher) if switcher else cod[2] if cod and len(cod[2]) > 1 else sorted(folders) if folders else _supported([(path, data) for path, data, _, _ in usable])
    return usable, switcher, cod, allowed


def describe(game, ctx=None):
    root = _root(game)
    usable, switcher, cod, allowed = _survey(root, ctx)
    multilingual = bool(cod and len(cod[2]) > 1)
    # A Call of Duty install holding one language cannot change it, whatever an emulator settings file beside it says.
    only = NAMES.get(cod[2][0]) if cod and len(cod[2]) == 1 else ''
    if not only and not usable and not switcher and not multilingual and unreal_project(root):
        # An Unreal Engine game without a settings file takes its language at launch (`-culture=`).
        current = game.get('unreal_language') if game.get('unreal_language') in NAMES else None
        return {'ok': True, 'supported': True, 'current': current, 'current_label': NAMES[current] if current else tr('Par défaut du jeu', 'Game default'),
                'listed_by_game': False, 'options': [{'id': key, 'label': name} for key, name in LANGUAGES], 'files': 0, 'method': 'unreal'}
    if only or (not usable and not switcher and not multilingual):
        return {'ok': True, 'supported': False, 'reason': tr(f'Une seule langue est installée pour ce jeu ({only}).', f'Only one language is installed for this game ({only}).') if only
                else tr('Aucun réglage de langue reconnu dans ce jeu : changer la langue depuis les options du jeu.', 'No language setting recognised in this game: change the language from the game’s options.')}
    if switcher:
        active = [key for key, pairs in switcher.items() if _switched(pairs)]
        values = active[:1] if len(active) == 1 else [None]
    elif multilingual:
        values = [cod[1]]
    else:
        # A line shipped commented out follows the game's default: it only counts when no file sets a language.
        values = sorted({value for _, _, _, value in usable if value}) or ['']
    current = values[0] if len(values) == 1 and values[0] else None
    label = NAMES[current] if current else tr('Par défaut du jeu', 'Game default') if values == [''] else tr('Plusieurs valeurs', 'Several values')
    options = [{'id': key, 'label': name} for key, name in LANGUAGES if allowed is None or key in allowed]
    return {'ok': True, 'supported': True, 'current': current, 'current_label': label, 'listed_by_game': allowed is not None, 'options': options,
            'files': len(usable) + (len(next(iter(switcher.values()))) if switcher else 0) + (1 if multilingual else 0)}


def apply(game, language, ctx=None):
    if not isinstance(language, str) or language not in NAMES:
        raise ValueError(tr('Langue inconnue', 'Unknown language'))
    root = _root(game)
    usable, switcher, cod, allowed = _survey(root, ctx)
    multilingual = bool(cod and len(cod[2]) > 1)
    if cod and len(cod[2]) == 1:
        raise ValueError(tr('Une seule langue est installée pour ce jeu', 'Only one language is installed for this game'))
    if not usable and not switcher and not multilingual and unreal_project(root):
        # Kept in the game's entry and written into its launcher by the caller (`method`): nothing in the game is touched.
        changed = int(game.get('unreal_language') != language)
        game['unreal_language'] = language
        return {'ok': True, 'language': language, 'label': NAMES[language], 'files': 0, 'changed': changed, 'method': 'unreal'}
    if not usable and not switcher and not multilingual:
        raise ValueError(tr('Aucun réglage de langue reconnu dans ce jeu', 'No language setting recognised in this game'))
    if allowed is not None and language not in allowed:
        raise ValueError(tr('Cette langue n’est pas fournie avec ce jeu', 'This language does not come with this game'))
    changed = total = 0

    def write(path, fresh, old):
        nonlocal changed, total
        total += 1
        if fresh != old:
            safe_atomic_write(path, fresh, path.stat().st_mode & 0o777, ctx=ctx)
            changed += 1

    if switcher:
        for source, target in switcher[language]:
            write(target, safe_read_bytes(source, ctx=ctx, max_bytes=SWITCH_FILE), safe_read_bytes(target, ctx=ctx, max_bytes=SWITCH_FILE * 4))
    if multilingual:
        old = safe_read_bytes(cod[0], ctx=ctx, max_bytes=SWITCH_FILE * 4)
        first, _, rest = old.partition(b'\n')
        write(cod[0], language.encode('ascii') + (b'\r' if first.endswith(b'\r') else b'') + b'\n' + rest, old)
    for path, data, match, _ in usable:
        # The comment mark of a line shipped disabled is dropped; indentation, key spelling, spacing and line ending stay.
        line = match.group(1) + match.group(3) + _spelling(path, language).encode('ascii') + match.group(5) + match.group(6)
        write(path, data[:match.start()] + line + data[match.end():], data)
    return {'ok': True, 'language': language, 'label': NAMES[language], 'files': total, 'changed': changed}
