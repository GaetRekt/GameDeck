"""Fresh-install ownership boundary for the Inno worker; no update overlays."""
import json
import re
import shutil
from pathlib import Path

from .inno_installer import is_windows_pe; from .start_menu_links import prefer_declared, prefer_written
from .safety import is_within
from .user_io import safe_atomic_write;from .i18n import tr

MARKER = '.gamedeck-inno-job.json'


def _create_user_directory(pipe, destination):
    user = getattr(pipe, 'user', None)
    if user and user.privileged:
        result = user.run(['mkdir', '-m', '700', '--', str(destination)],
                          capture_output=True, text=True, timeout=30)
        if result.returncode:
            if destination.exists():
                raise FileExistsError(str(destination))
            raise PermissionError(tr('Impossible de créer le dossier sous l’utilisateur Decky', 'Cannot create the folder as the Decky user'))
    else:
        destination.mkdir(mode=0o700)


def reserve_destination(pipe, job):
    if job.get('update_mode'):
        raise RuntimeError(tr('Le mode Inno suivi ne remplace pas une installation existante', 'The tracked Inno mode does not replace an existing installation'))
    gid = pipe._game_id(job)
    existing = [r for r in pipe.library.list() if not (r.get('installation_state') == 'missing' and not (r.get('install_dir') and Path(str(r['install_dir'])).exists()))]  # A row whose folder is gone (eight CoD)
    if any(row.get('id') == gid or (job.get('catalog_id') and row.get('catalog_id') == job['catalog_id']) for row in existing):
        raise RuntimeError(tr('Jeu déjà installé : passer par sa mise à jour', 'Game already installed: use its update path'))
    final = Path(pipe._final_dir(job))
    if not final.is_absolute() or final.is_symlink() or not pipe.installer._managed(final):
        raise RuntimeError(tr('Destination Inno non autorisée', 'Inno destination not allowed'))
    pipe._ensure_dir(final.parent)
    if shutil.disk_usage(final.parent).free < 512 * 1024 * 1024:
        raise RuntimeError(tr('Espace disque insuffisant pour préparer l’installation Inno', 'Not enough space on the disk to prepare the Inno installation'))
    try:
        _create_user_directory(pipe, final)
    except FileExistsError:
        marker = final / MARKER
        if final.is_symlink() or not final.is_dir() or marker.is_symlink() or not marker.is_file() or marker.stat().st_size > 4096:
            raise RuntimeError(tr('Destination déjà présente : aucun fichier remplacé', 'Destination already there: no file replaced'))
        record = json.loads(marker.read_text())
        if record != {'schema': 1, 'job_id': job['id']}:
            raise RuntimeError(tr('Destination appartenant à une autre installation', 'Destination belonging to another installation'))
    else:
        pipe._ensure_dir(final)
        safe_atomic_write(final / MARKER, json.dumps({'schema': 1, 'job_id': job['id']}).encode(),
                          mode=0o600, ctx=getattr(pipe, 'user', None))
    return final


_INSTALLER_TEMP = re.compile(r'freearc\d+\.tmp')


def drop_empty_installer_temps(destination):
    """DODI's setups leave empty `freearc<digits>.tmp` folders in the game's folder — 4 in Advanced Warfare,
    up to 6 in other games. Once the setup succeeded, the empty ones go; nothing else is touched."""
    try:
        for entry in Path(destination).iterdir():
            if _INSTALLER_TEMP.fullmatch(entry.name) and entry.is_dir() and not entry.is_symlink() and not any(entry.iterdir()):
                entry.rmdir()
    except OSError:
        pass


def installed_candidates(pipe, destination, recipe, title='', prefix='', before=None):
    drop_empty_installer_temps(destination)
    # A setup's game folder is big — Borderlands: The Pre-Sequel has 10 742 files, and the analysis stopped at
    # its first 5 000, before Binaries/Win32: « sans lanceur de jeu reconnu ». Only executables can
    # be registered here, so only they are looked at, in a walk bounded at 200 000 entries.
    analyzer = pipe.analyzer
    if getattr(analyzer, 'max_files', 0) < 200_000 and hasattr(analyzer, 'max_files'):
        analyzer = type(analyzer)(max_files=200_000)
    result = analyzer.analyze(destination, recipe, extra_filter=lambda p: p.suffix.lower() == '.exe', title=title)
    # Never register setup/uninstaller/verification helpers, even if they are the only executable or a recipe points to them.
    rows = [row for row in result.get('candidates', []) if row.get('kind') == 'windows-executable'
            and row.get('score', 0) > 20 and not pipe.analyzer.suspicious_launcher(row['path'])
            and 'quicksfv' not in Path(row['path']).stem.casefold()
            and is_within(row['path'], destination) and is_windows_pe(row['path'])]
    prefer_written(rows, before, destination); prefer_declared(rows, prefix, destination) if prefix else None   # what the setup wrote, then what its own shortcuts lead to, is the game
    return {**result, 'candidates': rows, 'recommended': rows[0] if rows else None}
