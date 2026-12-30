"""Placement policy for LinuxRuleZ / YAD Simple Installer payloads.

Fresh YSI installs differ from ordinary archives: the installer payload owns the
actual game-directory name. GameDeck therefore extracts into a hidden staging root
on the selected library volume and only resolves the final destination after the
installer-created directory is known. Updates never rename the existing install_dir.
"""
from pathlib import Path

from .safety import is_within, safe_id
from .i18n import tr

_STAGE_NAME = '.gamedeck-staging'


def ysi_library_root(installer, job, update_target=None):
    """Return the library root used for staging and fresh-install placement."""
    if not (job or {}).get('update_mode'):
        return Path(installer._install_root((job or {}).get('install_root') or None)).resolve()
    target = Path(update_target).resolve() if update_target else None
    if target is not None:
        roots = []
        for raw in installer._allowed_roots():
            try:
                root = Path(raw).resolve()
            except OSError:
                continue
            if is_within(target, root):
                roots.append(root)
        if roots:
            return max(roots, key=lambda p: len(p.parts))
    return None


def ysi_work_root(installer, fallback_root, job, update_target=None):
    """Hidden per-job YSI staging root, preferably on the destination filesystem."""
    library = ysi_library_root(installer, job, update_target)
    base = library or Path(fallback_root).resolve()
    return base / _STAGE_NAME / 'ysi' / safe_id((job or {}).get('id') or 'job'), library


def ysi_fresh_destination(library_root, extracted_dir):
    """Resolve a fresh install from the top directory created by the YSI payload."""
    if library_root is None:
        raise RuntimeError(tr('Bibliothèque YSI introuvable', 'YSI library not found'))
    root = Path(library_root).resolve()
    extracted = Path(extracted_dir)
    name = extracted.name.strip()
    if not name or name in {'.', '..', _STAGE_NAME} or Path(name).name != name:
        raise RuntimeError(tr('Nom de dossier créé par l’installateur YSI invalide', 'Invalid folder name created by the YSI installer'))
    final = root / name
    if not is_within(final, root):
        raise RuntimeError(tr('Destination YSI hors de la bibliothèque autorisée', 'YSI destination outside the allowed library'))
    # A full LinuxRuleZ/YSI payload can also be used to refresh an existing
    # installation.  Keep the destination and let TorrentYsiMixin apply a
    # transactional overlay: files present in the new payload replace their old
    # counterparts while unrelated files in the game directory are preserved.
    # Symlinks are still refused so a same-name payload can never redirect writes
    # outside the selected GameDeck library.
    if final.is_symlink():
        raise RuntimeError(tr(f'Destination YSI refusée : lien symbolique {final}', f'YSI destination refused: symbolic link {final}'))
    if final.exists() and not final.is_dir():
        raise RuntimeError(tr(f'Destination YSI invalide : {final}', f'Invalid YSI destination: {final}'))
    return final



def ysi_payload_name(info):
    """Top directory announced by the YSI header (``app=``), '' when unusable."""
    name=str((info or {}).get('name') or '').strip()
    return name if name and Path(name).name==name and name not in {'.','..',_STAGE_NAME} else ''


def ysi_destination_owner(final, library, catalog_id=''):
    """Title of another, non-adopted library game installed in ``final`` (or below), else ''.

    An existing same-name folder is overlaid (payload files replace their old
    counterparts, other files are kept). The one refusal is a folder that already holds a
    *different* GameDeck game: both entries would share files and uninstalling one would
    delete the other. The same catalogue game is a reinstall, and adopted shortcuts never
    delete files on uninstall, so both are allowed (``Forza Horizon 6/game`` adopted
    shortcut + full payload owning ``Forza Horizon 6``).
    """
    try:
        actual=Path(final).expanduser().resolve();rows=library.list() if library else []
    except (OSError, AttributeError):return ''
    wanted=str(catalog_id or '')
    for game in rows or []:
        game=game or {}
        if game.get('adopted_external') or (wanted and str(game.get('catalog_id') or '')==wanted):continue
        for key in ('install_dir','wrapper_dir'):
            raw=str(game.get(key) or '').strip()
            if not raw:continue
            try:registered=Path(raw).expanduser().resolve()
            except OSError:continue
            if registered==actual or is_within(registered,actual):
                return str(game.get('title') or game.get('id') or registered.name)
    return ''


def ysi_extracted_dir(work_base, info):
    """Return the single top-level directory produced by a YSI payload."""
    base=Path(work_base)
    app=str((info or {}).get('name') or '').strip()
    expected=(base/app) if app and Path(app).name==app and app not in {'.','..'} else None
    if not expected or not expected.is_dir():
        dirs=[x for x in base.iterdir() if x.is_dir() and not x.is_symlink()] if base.is_dir() else []
        expected=dirs[0] if len(dirs)==1 else None
    return expected if expected and expected.is_dir() else None

def cleanup_ysi_work(work):
    """Remove empty hidden staging parents after the per-job directory is gone."""
    p = Path(work)
    for parent in (p.parent, p.parent.parent):
        try:
            parent.rmdir()
        except OSError:
            pass


def ysi_update_layout_error(installer, job, update_target, info):
    """Refuse a legacy update root that would lay a full YSI payload beside/below its package root.

    The repair action can migrate old ``gsh-*`` installs or widen an adopted ``.../game``
    update root safely before the expensive extraction starts.
    """
    if not (job or {}).get('update_mode') or update_target is None:
        return ''
    name=ysi_payload_name(info)
    if not name:
        return ''
    try:
        current=Path(update_target).expanduser().resolve()
        roots=[]
        for raw in installer._allowed_roots():
            try:root=Path(raw).expanduser().resolve()
            except OSError:continue
            if is_within(current,root):roots.append(root)
        if not roots:return ''
        root=max(roots,key=lambda p:len(p.parts));canonical=(root/name).resolve()
    except OSError:
        return ''
    if current==canonical:
        return ''
    legacy=current.name.startswith('gsh-') or (current.name.casefold()=='game' and current.parent==canonical)
    if not legacy:
        return ''
    return tr(f'Placement LinuxRuleZ historique détecté : la mise à jour viserait {current} au lieu de {canonical}. '
              'Utiliser « Corriger le dossier LinuxRuleZ » dans Gérer avant de relancer la mise à jour.',
              f'Former LinuxRuleZ placement found: the update would target {current} instead of {canonical}. '
              'Use « Fix the LinuxRuleZ folder » in Manage before starting the update again.')
