"""A setup that « ended with 0 » without having run is not a finished installation.

Drox Operative 1.043 (GOG): after a first silent setup stopped on its wizard, the same job was
tried with UMU-Proton-10.0-4. The wrapper said ``sniper_platform_*`` was missing and UMU not initialised, and returned 0:
no Inno log was written, the prefix stayed empty, and the destination held only GameDeck's marker. GameDeck took the
installation as done and stopped on « choose the launcher » in an empty folder.

A setup that returns 0 while its own log was never written and the destination holds nothing but the marker did not
run: the job goes back to « ready » with that sentence, its download and its setup kept, so that another compatibility
tool can be chosen. A destination with files in it is finished as before, log or not.
"""
from pathlib import Path

from .torrent_inno_paths import MARKER
from .i18n import tr


def _wrote(log):
    try:
        return Path(log).is_file() and Path(log).stat().st_size > 0
    except OSError:
        return False


def _empty(folder):
    try:
        return not folder.is_dir() or all(entry.name == MARKER for entry in folder.iterdir())
    except OSError:
        return False


def refuse_unrun(log, temp, job=None):
    """Raises when the setup did not run at all; returns None otherwise. An update installed aside has its own rule
    (« rien placé », torrent_inno_update)."""
    final = Path(str((temp or {}).get('install_dir') or ''))
    if (job or {}).get('update_mode') or _wrote(log) or not str((temp or {}).get('install_dir') or '') or not _empty(final):
        return None
    tool = Path(str((temp or {}).get('compat_tool') or '')).name or str((temp or {}).get('runner') or '')
    raise RuntimeError(tr(f'L’outil de compatibilité ({tool}) a rendu 0 sans lancer l’installeur : aucun journal de l’installeur, dossier du jeu vide. '
                          'Rien n’est enregistré ; le téléchargement et l’installeur sont gardés. Choisir un autre Proton, puis « Continuer l’installation ».',
                          f'The compatibility tool ({tool}) returned 0 without starting the setup: no setup log, empty game folder. '
                          'Nothing is registered; the download and the setup are kept. Choose another Proton, then « Continue the install ».'))


__all__ = ['refuse_unrun']
