"""An unpacked download that holds no program at all is not a game to choose a launcher for.

Measured on a console (Carrion · FitGirl, first method listed, a link announced ready): the hoster
served a 164-byte archive whose only file was a text notice (« This content has been restricted… »). GameDeck
unpacked it and stopped on « Extraction terminée · sélection requise » with nothing to select. Such a payload is now
refused as what it is: the link does not deliver the game.
"""
import os
import shutil
from pathlib import Path
from .i18n import tr

MAX_WALK = 5000


class EmptyPayload(RuntimeError):
    """Raised for the job; `job_status` tells the install step to leave it in error, not « ready » to try again."""
    job_status = 'error'


def _measure(root):
    count = size = 0
    for folder, _dirs, names in os.walk(root):
        for name in names:
            count += 1
            try:
                size += os.lstat(os.path.join(folder, name)).st_size
            except OSError:
                pass
            if count >= MAX_WALK:
                return count, size
    return count, size


def refuse_empty_payload(job, work, analysis, updating=False, archive=None):
    """Remove `work` and raise when the fresh unpacked tree has no candidate (no program, installer or archive).

    Never for an update: a patch may hold data files only. Never on a walk that stopped before the end: a tree
    larger than the analysis reads proves nothing about what it holds.

    When the download holds other archives, the job stays on the
    choice — not in error — and the sentence names the archive opened and the others, one of which can be chosen."""
    if updating or (analysis.get('candidates') or analysis.get('truncated') if isinstance(analysis, dict) else None):
        return
    count, size = _measure(Path(work))
    shutil.rmtree(work, ignore_errors=True)
    files = f'{count} fichier' + ('s' if count > 1 else '')
    from .archive_rank import other_archives
    others = other_archives(job, archive) if archive is not None else []
    if others:
        named, listed = Path(str(archive)).name, ', '.join(others[:4])
        error = EmptyPayload(tr(f'L’archive {named} ne contient aucun programme ({files}, {size} octets). Choisir une autre archive du téléchargement : {listed}.',
                                f'The archive {named} holds no program ({count} file{"s" if count > 1 else ""}, {size} bytes). Choose another archive of the download: {listed}.'))
        error.job_status = 'needs-selection'
        raise error
    raise EmptyPayload(tr(f'Ce lien ne livre pas le jeu : le contenu téléchargé ne contient aucun programme ({files}, {size} octets). Choisir une autre méthode.',
                          f'This link does not deliver the game: the downloaded content holds no program ({count} file{"s" if count > 1 else ""}, {size} bytes). Choose another method.'))


def launch_choices(analysis):
    """The programs a person could really have to choose between, in an unpacked game.

    Not the redistributables and uninstallers the analysis marks as auxiliary tools (Carrion · SteamRIP asked for a choice among `Carrion.exe` and five installers of `_CommonRedist`), and not a helper
    the analysis itself rates as no launcher when a real one is there (Hollow Knight: `UnityCrashHandler64.exe`,
    rated 10, beside the game rated 70). A tree whose only program is rated low keeps that program as its choice."""
    from .launcher_loader import mark_loader
    loader = mark_loader(analysis)  # A release that ships a Steam-emulator loader is started through it: nothing to choose.
    if loader is not None:
        return [loader]
    rows = [row for row in (analysis.get('candidates') or []) if isinstance(row, dict) and row.get('kind') != 'archive' and row.get('installable') is not False]
    return [row for row in rows if int(row.get('score') or 0) > 20] or rows


def twins_only(recommended, playable):
    """True when the only programs a person could choose between are a game's solo program — already retained — and
    its multiplayer twin: nothing is left to ask. Measured on a console: Modern Warfare 2 · SteamRIP
    stopped on « Extraction terminée · sélection requise » between `iw4sp.exe` and `iw4mp.exe`, and « Continuer
    l'installation » then took the solo one without showing any choice."""
    from .torrent_archive_choice import TWIN_NOTE
    if not isinstance(recommended, dict) or recommended.get('selection_note') != TWIN_NOTE:
        return False
    mine = Path(str(recommended.get('relative') or ''))
    wanted = {(str(mine.parent), mine.name.casefold()), (str(mine.parent), mine.stem.casefold()[:-2] + 'mp' + mine.suffix.casefold())}
    return {(str(Path(str(row.get('relative') or '')).parent), Path(str(row.get('relative') or '')).name.casefold()) for row in playable} == wanted


def native_beside_windows(recommended, analysis, confident):
    """A release that ships the same game for Linux and Windows. On this Linux console the native program is the
    choice; its Windows twins are no doubt. Warsow 2.1.2 (warsow.net's unified archive) stopped
    on « sélection requise » between `warsow.x86_64`, `warsow_x64.exe` and `warsow_x86.exe`, all three rated 100."""
    if not isinstance(recommended, dict) or recommended.get('kind') != 'native-executable':
        return False
    rows = [row for row in (analysis.get('candidates') or []) if isinstance(row, dict) and row.get('kind') != 'windows-executable']
    return confident({'candidates': rows})
