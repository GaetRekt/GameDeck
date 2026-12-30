"""The English of what the screen reads of a community-client profile (step 6); the French stays in PROFILES."""
from .i18n import tr

_SHOWN_EN = {
    'northstar': {'linux': 'Proton / Wine documented',
                  'requirements': 'Titanfall 2 installed and activated, launched once already. The Northstar client must be present in this folder.'},
    'plutonium': {'requirements': 'World at War, Black Ops, Black Ops II or Modern Warfare 3 installed with GameDeck. Free Plutonium account to play online; “Play offline” (solo, LAN) without an account. Official client prepared in a private space; sign-in to do once from the Steam shortcut to play online.'},
    'cb-launcher': {'linux': 'Proton documented',
                    'requirements': 'Set up automatically for Call of Duty 2, Call of Duty 4 and Modern Warfare 2 (single-player, multiplayer), and Black Ops 4 (offline, online). Official client kept apart from the game; an account depending on the mode.'},
    'venice-unleashed': {'linux': 'Compatibility to check', 'requirements': 'Battlefield 3 activated and launched once already; no GameDeck profile available.'},
    'warsaw': {'game': 'Base game to check', 'linux': 'Compatibility to check', 'requirements': 'Distribution, requirements and GameDeck profile to check.'},
    'eldewrito': {'linux': 'Compatibility to check', 'requirements': 'Base game, distribution and GameDeck profile to check.'},
}


# A standalone client's sheet in plain words — what it brings and what to know before playing; its
# release, patches, pinned files, server lists and the way out of each game stay under « Détails techniques » (requirements).
SUMMARY = {
    'openra': ('Red Alert, Tiberian Dawn et Dune 2000, gratuits et sans compte. Au premier lancement, le jeu propose lui-même de '
               'télécharger ses données.', 'Red Alert, Tiberian Dawn and Dune 2000, free and with no account. At the first launch, the game '
               'offers to download its data itself.'),
    'odamex': ('Freedoom, un DOOM libre, gratuit et sans compte. La plupart des serveurs demandent le DOOM commercial : ceux-là sont grisés.',
               'Freedoom, a free DOOM, with no account. Most servers ask for the commercial DOOM: those are greyed out.'),
    'cncnet': ('Tiberian Sun, gratuit et sans compte. Au premier lancement, accepter la mise à jour que propose le client : les salons '
               'l’exigent.', 'Tiberian Sun, free and with no account. At the first launch, accept the update the client offers: the lobbies need it.'),
    'oldunreal': ('Unreal Tournament et UT2004, gratuits et sans compte. « Installer » accepte pour vous les conditions d’utilisation '
                  'd’Epic Games, que l’installateur officiel demande.', 'Unreal Tournament and UT2004, free and with no account. “Install” '
                  'accepts Epic Games’ terms of service for you, as the official installer asks.'),
    'toontown': ('Gratuit, mais un compte Toontown Rewritten est nécessaire : il se crée sur le site du jeu et se saisit dans la fenêtre '
                 'du launcher.', 'Free, but a Toontown Rewritten account is needed: it is created on the game’s site and typed in the '
                 'launcher’s window.'),
}


def shown(profile):
    """The profile as the screen reads it, in the language of the interface."""
    from .community_standalone_recipes import SHOWN_EN
    out = profile | {k: tr(profile[k], en) for k, en in (_SHOWN_EN.get(profile['id']) or SHOWN_EN.get(profile['id'], {})).items()}
    if profile.get('id') in SUMMARY:
        out['summary'] = tr(*SUMMARY[profile['id']])
    return out
