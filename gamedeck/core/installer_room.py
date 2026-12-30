"""A repack's error window on a nearly full disk is said as the disk, not as a corrupt archive.

On a console — Never Grave (3 047 MiB free at the start, 147 MiB right after) and Running With
Rifles (twice: 5 to 7 MiB left) stopped on « ISDone.dll »; GameDeck said « corrupt or incomplete archive ». The volumes
passed their MD5 lists, and the same jobs installed once more room was free (Running With Rifles wrote 7.5 GiB in passing
for a 631 MiB game). When the disk of the destination has less than ``LOW`` free at the failure, the sentence says so, gives
the free space, and no longer calls the archive corrupt.
"""
import shutil
from pathlib import Path

from .i18n import tr

LOW = 1024 ** 3


def _free(path):
    path = Path(str(path or ''))
    while str(path) and not path.exists() and path != path.parent:
        path = path.parent
    try:
        return shutil.disk_usage(path).free if str(path) else None
    except OSError:
        return None


def with_low_room(diagnostic, pipe, jid, result=None):
    """``diagnostic`` unchanged, or said as a full disk when the installer's error window came with little room left.

    A setup that ended with an error code and no other explanation (« Installer ended with code 5 », 143 MB left) while the
    disk of its destination is nearly full is said as the full disk too."""
    code = (result or {}).get('exit_code') if isinstance(result, dict) else None
    bare = not diagnostic and type(code) is int and code != 0
    if not bare and (not isinstance(diagnostic, dict) or diagnostic.get('code') != 'installer_error_window'):
        return diagnostic
    job = pipe.get(jid, False) if hasattr(pipe, 'get') else None
    free = _free((job or {}).get('install_destination') or (job or {}).get('install_work_root'))
    if free is None or free >= LOW:
        return diagnostic
    mib = f'{free / 1024 ** 2:.0f}'
    if bare:
        return {'code': 'installer_exit_low_room', 'exit_code': code, 'free_bytes': free, 'package_corrupt': None,
                'message': tr(f'Disque plein : l’installeur s’est arrêté (code {code}) avec {mib} Mo libres sur le disque du jeu. '
                              'Libérer de la place, puis « Continuer l’installation » ; les fichiers téléchargés sont gardés.',
                              f'Disk full: the setup stopped (code {code}) with {mib} MB free on the game\'s drive. '
                              'Free some room, then « Continue the install »; the downloaded files are kept.')}
    window = diagnostic.get('window') or ''
    return {**diagnostic, 'code': 'installer_error_low_room', 'free_bytes': free, 'package_corrupt': None,
            'message': tr(f'L’installeur s’est arrêté sur « {window} » avec le disque presque plein ({mib} Mo libres) : une extraction de repack '
                          'écrit souvent bien plus que la taille finale du jeu. Libérer de la place, puis « Continuer l’installation » ; '
                          'l’archive est gardée, sa corruption n’est pas démontrée.',
                          f'The setup stopped on « {window} » with the disk nearly full ({mib} MB free): a repack\'s extraction often '
                          'writes much more than the game\'s final size. Free some room, then « Continue the install »; the archive is '
                          'kept, its corruption is not proven.')}


__all__ = ['LOW', 'with_low_room']
