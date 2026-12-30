"""Path / identifier hardening helpers shared by the installer and pipelines.

Provider ids, filenames and install recipes come from remote JSON. They must
never be able to escape GameDeck's managed directories.
"""
import hashlib
import re
from pathlib import Path

from .redaction import redact_text
from .i18n import tr

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_id(value, max_len: int = 80) -> str:
    """Return a filesystem-safe single path component for ``value``.

    Already-safe ids are returned unchanged, so existing libraries keep their
    ids; unsafe ids get a short hash suffix to stay unique."""
    raw = str(value or "").strip()
    clean = _UNSAFE.sub("_", raw).strip("._-")
    if clean and clean == raw and len(clean) <= max_len and clean not in {".", ".."}:
        return clean
    digest = hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()[:10]
    base = clean[: max_len - 11] or "item"
    return f"{base}-{digest}"


def safe_filename(value, default: str = "download.bin") -> str:
    name = Path(str(value or "").replace("\\", "/")).name
    name = _UNSAFE.sub("_", name).lstrip(".")
    return name[:180] or default


def is_within(child, root, allow_equal: bool = False) -> bool:
    """True if ``child`` resolves strictly inside ``root``."""
    try:
        c = Path(child).resolve()
        r = Path(root).resolve()
    except (OSError, RuntimeError):
        return False
    if c == r:
        return allow_equal
    return r in c.parents


FORBIDDEN_ROOTS = {"/", "/bin", "/boot", "/dev", "/etc", "/home", "/lib", "/lib64", "/opt", "/proc",
                   "/root", "/run", "/sbin", "/srv", "/sys", "/tmp", "/usr", "/var", "/mnt", "/media",
                   "/run/media", "/var/mnt"}


def gamedeck_data_root(home) -> Path:
    """GameDeck's own per-user data tree (staging, saves, prefixes, backups, logs…)."""
    return Path(home) / "Games" / "GameDeck"


# Internal directories GameDeck itself creates below ``~/Games/GameDeck``.
GAMEDECK_DATA_DIRS = frozenset(x.casefold() for x in (
    "Backups", "diagnostics", "Downloads", "Installed", "Itch", "ItchPrereqs", "Logs",
    "Prefixes", "Runtime", "Saves", "TorrentStaging",
))


def is_gamedeck_data_path(path, home) -> bool:
    """True for ``~/Games/GameDeck`` itself or one of GameDeck's internal directories in it.

    The default library root is ``~/Games``, which also holds GameDeck's own data
    tree. A source id resolving to ``GameDeck`` used to make an install swap that tree away
    and delete it (transfers, saves backups, Wine prefixes). The data root and its internal
    directories are never a game folder; deeper paths (``Prefixes/<game>``) and games in a
    library deliberately configured as ``~/Games/GameDeck`` keep their normal policy.
    """
    try:
        p = Path(str(path)).expanduser().resolve()
        d = gamedeck_data_root(home).resolve()
    except (OSError, RuntimeError, ValueError):
        return False
    return p == d or (p.parent == d and p.name.casefold() in GAMEDECK_DATA_DIRS)


def safe_install_name(base, raw_id, home) -> str:
    """Folder name for a fresh install below ``base`` that never aliases GameDeck data.

    Case-insensitive on purpose: a case-folding volume, a later move or a backup tool must
    never confuse a game folder with ``~/Games/GameDeck`` or one of its internal folders."""
    name = safe_id(raw_id)
    data = gamedeck_data_root(home)
    try:
        b = Path(base).expanduser().resolve()
        clash = (b == data.parent.resolve() and name.casefold() == data.name.casefold()) or (
            b == data.resolve() and name.casefold() in GAMEDECK_DATA_DIRS)
    except (OSError, RuntimeError):
        clash = False
    return f"{name}-game" if clash or is_gamedeck_data_path(Path(base) / name, home) else name


def _decky_homebrew_roots(home):
    import os as _os
    roots = []
    for raw in (_os.environ.get("DECKY_HOME"), str(Path(home) / "homebrew")):
        if not raw:
            continue
        try:
            r = Path(raw).expanduser().resolve()
        except (OSError, RuntimeError):
            continue
        if r not in roots:
            roots.append(r)
    return roots


def validate_install_root(raw, home) -> str:
    """Return an error message if ``raw`` is not an acceptable install root, else ''."""
    if not raw:
        return ""
    p = Path(str(raw)).expanduser()
    if not p.is_absolute():
        return tr("Le dossier d'installation doit être un chemin absolu", 'The install folder must be an absolute path')
    try:
        r = p.resolve()
        h = Path(home).resolve()
    except (OSError, RuntimeError) as e:
        return tr('Chemin invalide : ', 'Invalid path: ') + redact_text(e)
    if str(r) in FORBIDDEN_ROOTS:
        return tr("Dossier système refusé : choisir un sous-dossier dédié (ex. /mnt/jeux/GameDeck)", 'System folder refused: choose a dedicated subfolder (e.g. /mnt/games/GameDeck)')
    if r == h or r in h.parents:
        return tr("Le dossier personnel (ou un parent) est refusé : choisir un sous-dossier dédié", 'The home folder (or a parent) is refused: choose a dedicated subfolder')
    # Decky's own tree (plugins, settings, data, logs) is root-owned plugin state.
    # An earlier version accepted e.g. ~/homebrew/settings as a library, which then failed later.
    for brew in _decky_homebrew_roots(home):
        if r == brew or brew in r.parents:
            return tr("Dossier de Decky Loader refusé : choisir un dossier dédié aux jeux", 'Decky Loader folder refused: choose a folder set aside for games')
    # The backend may run as root (plugin flag "root"); never let a user-chosen
    # location redirect root writes into system trees or someone else's directory.
    from .user_context import active
    ctx = active()
    if ctx is not None:
        err = ctx.path_error(r)
        if err:
            return err
    return ""


def is_elf(path) -> bool:
    """True if ``path`` is a regular file whose first 4 bytes are the ELF magic.

    Reads only the magic, never the whole file (the previous ``max_bytes=4`` made
    ``safe_open_read_binary`` reject any file larger than 4 bytes, so every real binary
    read as non-ELF). ``O_NONBLOCK`` + a regular-file check make a FIFO/device planted
    in a scanned payload return quickly instead of blocking the scan thread.
    """
    import os as _os
    import stat as _stat
    flags = _os.O_RDONLY | getattr(_os, "O_NONBLOCK", 0) | getattr(_os, "O_CLOEXEC", 0) | getattr(_os, "O_NOFOLLOW", 0)
    try:
        fd = _os.open(str(path), flags)
    except OSError:
        return False
    try:
        if not _stat.S_ISREG(_os.fstat(fd).st_mode):
            return False
        return _os.read(fd, 4) == b"\x7fELF"
    except OSError:
        return False
    finally:
        _os.close(fd)
