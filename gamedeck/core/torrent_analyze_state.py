"""Why a transfer cannot be analysed now, said for the state it is in.

a console. « Download not complete » was the answer to every analysis
asked outside the four states that have something to analyse — also for a transfer whose download had ended and whose
installation was running, and for one whose game was installed. The wording sent the caller looking for a download
that was not missing.
"""
from .i18n import tr
RUNNING = 'Le téléchargement est terminé et l’installation est en cours : rien à analyser pour le moment.'
INSTALLED = ('Ce transfert est déjà installé. Pour changer le programme du jeu : Gérer › Fichiers du jeu › '
             '« Programme lancé… » (ou get_game_programs puis set_game_executable).')
STOPPED = 'Ce transfert a été annulé : il n’a plus rien à analyser.'
WAITING = 'Download not complete'
RUNNING_EN = 'The download is finished and the installation is under way: nothing to analyse for now.'
INSTALLED_EN = ('This transfer is already installed. To change the game’s program: Manage › Game files › '
                '« Program started… » (or get_game_programs then set_game_executable).')
STOPPED_EN = 'This transfer was cancelled: it has nothing left to analyse.'
_EN = {RUNNING: RUNNING_EN, INSTALLED: INSTALLED_EN, STOPPED: STOPPED_EN}
_TEXT = {'installing': ('installing', RUNNING), 'installed': ('already-installed', INSTALLED), 'cancelled': ('cancelled', STOPPED)}


def not_ready(job):
    status = str((job or {}).get('status') or '')
    code, text = _TEXT.get(status, ('download-not-complete', WAITING))
    return {'ok': False, 'error': tr(text, _EN.get(text, text)), 'code': code, 'status': (job or {}).get('status')}
