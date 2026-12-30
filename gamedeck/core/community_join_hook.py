"""Deferred join for the clients that crash when `connect` runs from their start-up config: World at War, Black Ops.

Measured on a console (client r5369). `connect` in the start-up config crashes t4sp and t5sp, yet
both games execute another config file later in their start-up — ragdoll.cfg (World at War) and the gamepad
layout buttons_<name>.cfg (Black Ops) — and a loose copy of that file in the client's `raw` folder takes
precedence over the game's archive. GameDeck's copy is the game's own file followed by `vstr gamedeck_join`;
the start-up config only sets that variable. The variable rewrites itself when first run, so the server is
requested once: the later executions (Black Ops runs its layout file again at each map load) do nothing.
The variable is not archived by the game; the loose copy is removed by GameDeck's cleanup.
"""
import os
import re
import stat
import zipfile
from pathlib import Path

from .user_io import safe_atomic_write, safe_read_bytes
from .i18n import tr

# protocol key -> (client folder of loose files, file the game executes late; None: the layout named by its config)
HOOKS = {'t4sp': ('storage/t4/raw', 'ragdoll.cfg'), 't5sp': ('storage/t5/raw', None)}
TAIL = b'\n//gamedeck-join-hook\nvstr gamedeck_join\n'
LAYOUT = re.compile(rb'^seta?[ \t]+gpad_buttonsConfig[ \t]+"(buttons_[a-z0-9_]{1,32})"', re.M | re.I)
OURS = re.compile(r'ragdoll\.cfg|buttons_[a-z0-9_]{1,32}\.cfg')
MAX_FILE, MAX_ARCHIVES = 256 * 1024, 256


def line(where):
    """Start-up config line: a variable that requests the server once, then rewrites itself to a no-op."""
    return b'set gamedeck_join "set gamedeck_join set gamedeck_done 1; connect ' + where.encode('ascii') + b'"'


def hook_name(key, config):
    fixed = HOOKS[key][1]
    if fixed:
        return fixed
    match = LAYOUT.search(config)
    return (match.group(1).decode('ascii').lower() if match else 'buttons_default') + '.cfg'


def _regular(path):
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return False


def original(root, name):
    """The game's own copy of a config file, from the archive it reads it from (the last one in name order wins)."""
    root = Path(root)
    try:
        main = next((root / entry for entry in sorted(os.listdir(root)) if entry.casefold() == 'main' and stat.S_ISDIR(os.lstat(root / entry).st_mode)), None)
        archives = sorted((entry for entry in os.listdir(main) if entry.casefold().endswith('.iwd')), key=str.casefold) if main else []
    except OSError:
        return None
    for entry in reversed(archives[:MAX_ARCHIVES]):
        if not _regular(main / entry):
            continue
        try:
            with zipfile.ZipFile(main / entry) as archive:
                info = next((item for item in archive.infolist() if item.filename.casefold() == name), None)
                if info is not None and 0 < info.file_size <= MAX_FILE:
                    with archive.open(info) as stream:
                        data = stream.read(MAX_FILE + 1)
                    if len(data) <= MAX_FILE:
                        return data
        except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
            continue
    return None


def install(client, key, root, config, ctx=None):
    """Place the late-executed file with GameDeck's one extra line. Never over a file someone else put there."""
    folder = Path(client) / HOOKS[key][0]
    name = hook_name(key, config)
    try:
        real = stat.S_ISDIR(os.lstat(folder).st_mode)
    except OSError:
        real = False
    if not real:
        raise ValueError(tr('Lancer une première fois ce mode du jeu avant de rejoindre un serveur depuis le Catalogue.', 'Launch this mode of the game once before joining a server from the Catalog.'))
    data = original(root, name)
    if data is None:
        raise ValueError(tr('Fichier de configuration du jeu introuvable : rejoindre ce serveur depuis le jeu.', 'Game configuration file not found: join this server from the game.'))
    target, fresh = folder / name, data + TAIL
    if os.path.lexists(target):
        if not _regular(target):
            raise ValueError(tr('Fichier inattendu dans le client Plutonium : rejoindre ce serveur depuis le jeu.', 'Unexpected file in the Plutonium client: join this server from the game.'))
        existing = safe_read_bytes(target, ctx=ctx, max_bytes=MAX_FILE + len(TAIL))
        if existing == fresh:
            return name
        if not existing.endswith(TAIL):
            raise ValueError(tr('Un fichier personnalisé du même nom existe déjà dans le client Plutonium : rejoindre ce serveur depuis le jeu.', 'A custom file of the same name already exists in the Plutonium client: join this server from the game.'))
    safe_atomic_write(target, fresh, 0o644, ctx=ctx)
    return name


def remove(client, ctx=None):
    """Delete the loose copies GameDeck placed (recognised by their last lines). Returns how many."""
    removed = 0
    for folder in sorted({Path(client) / relative for relative, _ in HOOKS.values()}):
        try:
            names = [name for name in os.listdir(folder) if OURS.fullmatch(name.lower())][:64]
        except OSError:
            continue
        for name in names:
            path = folder / name
            try:
                if _regular(path) and safe_read_bytes(path, ctx=ctx, max_bytes=MAX_FILE + len(TAIL)).endswith(TAIL):
                    os.unlink(path)
                    removed += 1
            except (OSError, ValueError):
                continue
    return removed
