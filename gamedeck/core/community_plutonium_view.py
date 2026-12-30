"""Single-language view of a Call of Duty base game for the Plutonium client. Unprivileged; the game is never written.

Measured on a console (Black Ops, multilingual repack): the client validates every archive of
`main` and stops on « Failed to validate …\\main\\localized_German_iw00.iwd » when several languages lie side by
side. Shown a folder that holds only the archives of the language named by localization.txt, it starts in that
language (English, French, Italian, Russian and Spanish verified). That repack's German archives are refused
by the client even alone: nothing GameDeck can change, another language has to be chosen.

The view lives in GameDeck's private Plutonium space: links to the game's own entries, a real `main` folder
linking the shared archives and the chosen language's, and its own copy of localization.txt. Refreshing it
replaces links only; anything the client wrote there is kept.
"""
import os
import re
import stat
from pathlib import Path
from .i18n import tr

# Only where the refusal was measured. Modern Warfare 3 holds stray archives of other languages and starts as is.
CODES = {'t5'}
LOCALIZED = re.compile(r'localized_([a-z]+)_', re.I)
TEXT = 'localization.txt'
MAX_ENTRIES, MAX_TEXT = 4096, 256 * 1024
FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


def _names(path):
    names = sorted(os.listdir(path))
    if len(names) > MAX_ENTRIES or any('/' in name or name in ('.', '..') for name in names):
        raise ValueError(tr('Dossier du jeu inattendu pour une vue Plutonium', 'Unexpected game folder for a Plutonium view'))
    return names


def plan(root):
    """(top entries, name of `main`, its entries, {language: archives}) when the game holds several languages, else None."""
    root = Path(root)
    try:
        top = _names(root)
        main = next((name for name in top if name.casefold() == 'main' and stat.S_ISDIR(os.lstat(root / name).st_mode)), None)
        inner = _names(root / main) if main else []
    except OSError:
        return None
    by = {}
    for name in inner:
        match = LOCALIZED.match(name)
        if match:
            by.setdefault(match.group(1).lower(), []).append(name)
    return (top, main, inner, by) if len(by) > 1 else None


def _text(root):
    path = Path(root) / TEXT
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return None
        with open(path, 'rb') as stream:
            data = stream.read(MAX_TEXT + 1)
    except OSError:
        return None
    return data if len(data) <= MAX_TEXT else None


def chosen(root, by):
    """The language named by the game's localization.txt when its archives exist, else English, else the first one."""
    first = (_text(root) or b'').split(b'\n', 1)[0].strip().decode('ascii', 'ignore').lower()
    return first if first in by else 'english' if 'english' in by else sorted(by)[0]


def _drop_links(fd):
    for name in os.listdir(fd):
        if stat.S_ISLNK(os.lstat(name, dir_fd=fd).st_mode):
            os.unlink(name, dir_fd=fd)


def _link(fd, root, name):
    try:
        os.symlink(str(root / name), name, dir_fd=fd)
    except FileExistsError:
        pass  # Something the client wrote under this name: kept, and it wins.


def _folder(parent, name):
    try:
        os.mkdir(name, 0o700, dir_fd=parent)
    except FileExistsError:
        pass
    fd = os.open(name, FLAGS, dir_fd=parent)
    if os.fstat(fd).st_uid != os.geteuid():
        os.close(fd)
        raise ValueError(tr('Vue Plutonium non détenue par l’utilisateur', 'Plutonium view not owned by the user'))
    return fd


def refresh(space_fd, space, code, root):
    """Build or refresh `<space>/views/<code>` for the game at `root`. Returns (folder to give the client, language or '')."""
    root = Path(root)
    layout = plan(root) if code in CODES else None
    if layout is None:
        return str(root), ''
    top, main, inner, by = layout
    language = chosen(root, by)
    held = []
    try:
        for parent, name in ((space_fd, 'views'), (None, code), (None, main)):
            held.append(_folder(held[-1] if parent is None else parent, name))
        view, sub = held[1], held[2]
        _drop_links(view)
        _drop_links(sub)
        for name in top:
            if name.casefold() not in (main.casefold(), TEXT):
                _link(view, root, name)
        for name in inner:
            match = LOCALIZED.match(name)
            if not match or match.group(1).lower() == language:
                _link(sub, root / main, name)
        text = _text(root)
        if text is not None:
            first, _, rest = text.partition(b'\n')
            data = language.encode('ascii') + (b'\r' if first.endswith(b'\r') else b'') + b'\n' + rest
            target = os.open(TEXT + '.new', os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=view)
            with os.fdopen(target, 'wb') as stream:
                stream.write(data)
            os.replace(TEXT + '.new', TEXT, src_dir_fd=view, dst_dir_fd=view)
    finally:
        for fd in reversed(held):
            os.close(fd)
    return str(Path(space) / 'views' / code), language
