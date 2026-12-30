"""A silent Inno setup that stopped on a page of its wizard, said as such; its next try opens the wizard.

Four GOG setups — Din's Curse, Drox Operative, UnEpic, Descent II —
passed ``innoextract --test`` and ended with code 1 under ``/VERYSILENT``; their logs said « Current Page: Welcome » then
« Failed to proceed to next wizard page; aborting ». GameDeck said « Installer ended with code 1 » and, asked again, ran
the same silent setup again. Now the stop and its page are said, the archive is kept, and the job is marked
``inno_wizard_needed``: « Continuer l'installation » opens the setup's own wizard on screen (never an automatic try).
"""
import re

from .i18n import tr


def wizard_diagnostic(text):
    """The silent setup stopped on a
    page of its wizard before copying anything (« Failed to proceed to next wizard page; aborting »), code 1."""
    stop = re.search(r'(?i)failed to proceed to (?:the )?next wizard page', text)
    if not stop:
        return {}
    pages = re.findall(r'(?im)^(?:.*?\s)?(?:current page|wizard page)\s*:\s*([A-Za-z][\w ]{0,30}?)\s*$', text[:stop.start()])
    page = pages[-1].strip() if pages else ''
    named = f' « {page} »' if page else ''
    return {'code': 'inno_wizard_stopped', 'page': page, 'package_corrupt': None,
            'message': tr(f'L’installeur s’est arrêté sur sa page{named} en mode silencieux, avant de copier le jeu ; l’archive est gardée. '
                          '« Continuer l’installation » ouvre maintenant son assistant à l’écran : le suivre jusqu’au bout.',
                          f'The setup stopped on its page{named} in silent mode, before copying the game; the archive is kept. '
                          '« Continue the install » now opens its wizard on screen: follow it to the end.')}


__all__ = ['wizard_diagnostic']
