"""The line an installer policy shows while its setup runs, in the language of the interface (step 6).

The reviewed profiles (`inno_component_profiles`) and families (`inno_family`) keep their French line: they are data,
read when the module loads. The English one is looked up here when the line is written to the transfer.
"""
from .i18n import tr

_EN = {
    'Installation DODI · déverrouillage privé et progression fournie par le setup':
        'DODI installation · private unlock, progress given by the setup',
    'Fichiers du jeu · vérification MD5 après copie ; redistribuables optionnels exclus, prérequis gérés au lancement':
        'Game files · MD5 check after the copy; optional redistributables left out, prerequisites handled at launch',
    'Fichiers du jeu · vérification MD5 après copie ; DirectX web exclu, prérequis gérés au lancement':
        'Game files · MD5 check after the copy; web DirectX left out, prerequisites handled at launch',
    'Installation DODI automatisée · déverrouillage et copie dans son affichage privé':
        'Automated DODI installation · unlock and copy in its private display',
    'Fichiers du jeu · redistribuables optionnels exclus (.NET 4, XNA, DirectX) ; dépendances à vérifier au lancement':
        'Game files · optional redistributables left out (.NET 4, XNA, DirectX); dependencies to check at launch',
    'Fichiers du jeu · vérification MD5 après copie ; XNA et DirectX optionnels exclus, dépendances à vérifier au lancement':
        'Game files · MD5 check after the copy; optional XNA and DirectX left out, dependencies to check at launch',
    'Installation DODI · gabarit reconnu, déverrouillage privé si son écran d’accueil apparaît':
        'DODI installation · template recognised, private unlock if its welcome screen shows',
    'Fichiers du jeu · gabarit FitGirl reconnu, redistribuables optionnels exclus ; dépendances à vérifier au lancement':
        'Game files · FitGirl template recognised, optional redistributables left out; dependencies to check at launch',
}


def policy_message(policy):
    """The policy's line; a line without an English one stays as it is written."""
    text = str((policy or {}).get('message') or '')
    return tr(text, _EN.get(text, text))


__all__ = ['policy_message']
