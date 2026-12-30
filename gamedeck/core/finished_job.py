"""The line of a finished install whose game is no longer installed can be removed.

After Crab Champions and Content Warning were uninstalled, their
download lines still said « installé », and removing one with its files was refused: « Job déjà installé : désinstalle
le jeu depuis la bibliothèque » — which had been done. Whatever the line still held (a torrent kept for seeding, its
files in the staging folder) could not be let go.

When the game the line installed is gone from the library, removing the line is allowed: the torrent is let go, its
staging files are deleted when asked, and the line says why it ends. The game's own folder is never touched here — the
uninstall already dealt with it. While the game is installed, the refusal stands.
"""

from .redaction import redact_text
from .i18n import tr

GONE = 'Retiré · le jeu avait été désinstallé'
REFUSED = 'Job déjà installé : désinstaller le jeu depuis la bibliothèque'


def game_gone(pipe, job):
    """True only when the line names the game it installed and the library no longer has it."""
    gid = str((job or {}).get('installed_game_id') or '')
    library = getattr(pipe, 'library', None)
    if not gid or library is None:
        return False
    try:
        return not library.get(gid)
    except Exception:
        return False


def retire(pipe, job, delete_files=False):
    """``{'ok': True, 'game_removed': True}`` once the line of an uninstalled game is let go; None while it is installed."""
    if not game_gone(pipe, job):
        return None
    pipe._drop_torrent(job, delete_files)
    if delete_files:
        pipe._cleanup_staging(job)
    pipe._patch(job['id'], status='cancelled', state='cancelled', error='', install_message=tr(GONE, 'Removed · the game had been uninstalled'), extracting=False)
    return {'ok': True, 'game_removed': True}


def cancel_installed(pipe, job, delete_files=False):
    """The answer of ``cancel`` for a line at « installé »: let go when its game is gone, refused while it is installed."""
    try:
        return retire(pipe, job, delete_files) or {'ok': False, 'error': tr(REFUSED, 'Job already installed: uninstall the game from the library')}
    except Exception as exc:
        return {'ok': False, 'error': redact_text(exc)}


__all__ = ['GONE', 'REFUSED', 'cancel_installed', 'game_gone', 'retire']
