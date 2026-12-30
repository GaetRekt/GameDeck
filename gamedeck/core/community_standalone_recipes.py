"""Audited local table of the standalone community clients: no base game, the client brings the game.

Nothing remote gives a path, a command or an argument: every file is pinned here by URL, size and SHA-256, every
argument is written here, and a server address only ever fills the `join` template after `community_join.address`.
A newer client release changes the lobby protocol: it comes with an update of GameDeck, never by `releases/latest`.
"""
from .i18n import tr

OPENRA_RELEASE = 'release-20250330'
_OPENRA = 'https://github.com/OpenRA/OpenRA/releases/download/' + OPENRA_RELEASE + '/'

STANDALONE_PROFILES = (
    {'id': 'openra', 'name': 'OpenRA', 'game': 'Red Alert · Tiberian Dawn · Dune 2000', 'configurable': True, 'standalone': True,
     'linux': 'Natif (AppImage), sans Proton',
     'requirements': 'Rien d’autre que le client, gratuit et libre, sans compte : GameDeck télécharge OpenRA ' + OPENRA_RELEASE
                     + ' ; au premier lancement, le jeu propose lui-même ses données freeware (« Quick Install »). '
                     'Manette : gabarit clavier-souris de Steam, pointeur rapide ; une seule manette pendant la préparation du profil.',
     'documentation': 'https://www.openra.net/'},
)
SHOWN_EN = {
    'openra': {'linux': 'Native (AppImage), no Proton',
               'requirements': 'Nothing but the client, free and open, no account: GameDeck downloads OpenRA ' + OPENRA_RELEASE
                               + '; at first launch the game offers its freeware data itself (“Quick Install”). '
                               'Controller: Steam’s keyboard-and-mouse template, fast pointer; one controller while the profile is prepared.'},
}
STANDALONE_PROFILES += (
    {'id': 'odamex', 'name': 'Odamex', 'game': 'Freedoom (DOOM libre)', 'configurable': True, 'standalone': True,
     'linux': 'Natif (Flatpak), sans Proton',
     'requirements': 'Rien d’autre que le client, gratuit et libre, sans compte : GameDeck télécharge Freedoom 0.13.0 et installe Odamex depuis '
                     'Flathub pour l’utilisateur (s’il n’y est pas déjà). Manette lue par le jeu : l’allumer avant de lancer. '
                     'Pour quitter à la manette : Start › Quit Game, puis Haut sur YES (NO est choisi d’office) et A. '
                     'Les serveurs qui demandent DOOM ou DOOM II (la plupart) sont grisés : il faut le jeu commercial.',
     'documentation': 'https://odamex.net/'},
)
SHOWN_EN['odamex'] = {'linux': 'Native (Flatpak), no Proton',
                      'requirements': 'Nothing but the client, free and open, no account: GameDeck downloads Freedoom 0.13.0 and installs Odamex '
                                      'from Flathub for your user (unless it is there already). Controller read by the game: turn it on before launch. '
                                      'To quit with the pad: Start › Quit Game, then Up onto YES (NO is chosen by default) and A. '
                                      'Servers that ask for DOOM or DOOM II (most of them) are greyed: they need the commercial game.'}
STANDALONE_PROFILES += (
    {'id': 'cncnet', 'name': 'CnCNet', 'game': 'Tiberian Sun (freeware)', 'configurable': True, 'standalone': True,
     'linux': 'Proton (GE-Proton par UMU), préfixe privé',
     'requirements': 'Rien d’autre que le client, gratuit et sans compte : GameDeck télécharge l’installateur officiel CnCNet (225 Mo) et '
                     'l’installe sans fenêtre dans un espace privé, avec le pseudo que GameDeck utilise pour les autres launchers (public : tout le canal le voit). '
                     'Au premier lancement, le client propose sa mise à jour 8.0.1 : l’accepter, les salons l’exigent. '
                     'Les salons se rejoignent dans le client (canal IRC), pas depuis GameDeck ; « Ranked Match » demande un compte. '
                     'Manette : gabarit clavier-souris de Steam, pointeur rapide, menus du jeu petits en 1080p.',
     'documentation': 'https://cncnet.org/tiberian-sun'},
)
SHOWN_EN['cncnet'] = {'linux': 'Proton (GE-Proton through UMU), private prefix',
                      'requirements': 'Nothing but the client, free and with no account: GameDeck downloads the official CnCNet installer (225 MB) '
                                      'and installs it without a window in a private space, with the name GameDeck uses for the other launchers (public: the whole channel sees it). '
                                      'At first launch the client offers its 8.0.1 update: accept it, the lobbies need it. '
                                      'Rooms are joined in the client (an IRC channel), not from GameDeck; « Ranked Match » needs an account. '
                                      'Controller: Steam’s keyboard-and-mouse template, fast pointer, small game menus at 1080p.'}
STANDALONE_PROFILES += (
    {'id': 'oldunreal', 'name': 'OldUnreal', 'game': 'Unreal Tournament · UT2004', 'configurable': True, 'standalone': True, 'linux': 'Natif (amd64), sans Proton',
     'requirements': 'Rien d’autre que le client, gratuit et sans compte : GameDeck refait l’installation officielle d’OldUnreal (image du jeu, patch 469e '
                     'ou 3374, fichiers épinglés). « Installer » accepte pour vous les conditions d’utilisation d’Epic Games, que l’installateur officiel '
                     'demande : https://legal.epicgames.com/en-US/epicgames/tos. Manette : gabarit clavier-souris de Steam ; menus du jeu au pointeur, '
                     'petits en 1080p. Liste des serveurs : 333networks. Un serveur UT2004 « stats ENABLED » demande un identifiant de statistiques '
                     'propre au jeu : GameDeck n’en crée pas, en choisir un autre. Pour quitter : Start › Game › Quit (UT2004 : Exit, puis A sur YES).',
     'documentation': 'https://www.oldunreal.com/'},
)
SHOWN_EN['oldunreal'] = {'linux': 'Native (amd64), no Proton',
                         'requirements': 'Nothing but the client, free and with no account: GameDeck redoes OldUnreal’s official install (game image, '
                                         'patch 469e or 3374, pinned files). “Install” accepts Epic Games’ terms of service for you, as the official installer '
                                         'asks: https://legal.epicgames.com/en-US/epicgames/tos. Controller: Steam’s keyboard-and-mouse template; game menus '
                                         'with the pointer, small at 1080p. Server list: 333networks. A UT2004 server with « stats ENABLED » asks for a game-specific '
                                         'stats login: GameDeck creates none, choose another one. To quit: Start › Game › Quit (UT2004: Exit, then A on YES).'}
from . import community_standalone_toontown as _toontown   # Its profile and content live with its steps
STANDALONE_PROFILES += (_toontown.PROFILE,); SHOWN_EN['toontown'] = _toontown.SHOWN_EN
STANDALONE = frozenset(p['id'] for p in STANDALONE_PROFILES)
_FREEDOOM = 'https://github.com/freedoom/freedoom/releases/download/v0.13.0/freedoom-0.13.0.zip'


def _freedoom(iwad, title, sha256):
    return {'launcher': 'odamex', 'title': title, 'kind': 'flatpak', 'file': 'freedoom-0.13.0.zip', 'url': _FREEDOOM, 'size': 24143781,
            'sha256': '3f9b264f3e3ce503b4fb7f6bdcb1f419d93c7b546f4df3e874dd878db9688f59', 'version': 'Odamex 12 · Freedoom 0.13.0',
            'iwad': iwad, 'iwad_member': 'freedoom-0.13.0/' + iwad, 'iwad_sha256': sha256, 'join': '-connect {a}',
            'directory': 'odamex', 'input': None, 'peak': 24143781 + 1536 * 1024 * 1024, 'process': 'odamex'}


def _openra(mod, title, name, size, sha256):
    return {'launcher': 'openra', 'title': title, 'kind': 'appimage', 'file': name, 'url': _OPENRA + name, 'size': size,
            'sha256': sha256, 'version': OPENRA_RELEASE, 'mod': mod, 'join': 'Launch.Connect={a}', 'directory': 'openra',
            'input': 'standalone-kbm-v1', 'peak': size + 256 * 1024 * 1024, 'process': 'OpenRA'}


CONTENTS = {
    'openra:ra': _openra('ra', 'Red Alert', 'OpenRA-Red-Alert-x86_64.AppImage', 44026360,
                         '3cb71c7428188c8526dd8916993fc16fa17ba5f28a35968a8267f3db9f2186fe'),
    'openra:cnc': _openra('cnc', 'Tiberian Dawn', 'OpenRA-Tiberian-Dawn-x86_64.AppImage', 55323128,
                          'b3d202d1bf701be5989c41c256d19bd2b1788694df01e343ade865cf1190706b'),
    'openra:d2k': _openra('d2k', 'Dune 2000', 'OpenRA-Dune-2000-x86_64.AppImage', 47892984,
                          '7585986bf0cd488debaec3fadf853c1901003eff945dbad5de95b0b6bd781a67'),
    'odamex:freedoom2': _freedoom('freedoom2.wad', 'Freedoom: Phase 2', 'a8772e088847032510d97ba2312406a6998f21cbab44d4ff10696faa9c0ecd4b'),
    'cncnet:ts': {'launcher': 'cncnet', 'title': 'Tiberian Sun', 'kind': 'umu', 'file': 'ts-client-test4.exe',
                  'url': 'https://downloads.cncnet.org/Games/TiberianSun/ts-client-test4.exe', 'size': 225044842,
                  'sha256': 'a151ba551f2ebc219b099d0279ebaeaf91fac5c991b52c21657d3f0f7dbf3784', 'version': 'CnCNet · Tiberian Sun',
                  'marker': 'TS/TiberianSun.exe', 'join': '', 'directory': '', 'input': 'standalone-kbm-v1',
                  'peak': 225044842 + 3584 * 1024 * 1024, 'process': 'game.exe'},
    'odamex:freedoom1': _freedoom('freedoom1.wad', 'Freedoom: Phase 1', '7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d'),
}
from .community_standalone_oldunreal import CONTENTS as _OLDUNREAL   # stdlib only at its top: no import cycle
CONTENTS.update({key: dict(recipe, version='OldUnreal ' + ('469e' if key.endswith('ut99') else '3374')) for key, recipe in _OLDUNREAL.items()})
CONTENTS.update(_toontown.CONTENTS)


def content(key):
    """The recipe of one content (`openra:ra`), or a ValueError: never a recipe built from what a caller sent."""
    recipe = CONTENTS.get(key) if isinstance(key, str) else None
    if recipe is None:
        raise ValueError(tr('Contenu de client autonome inconnu', 'Unknown standalone client content'))
    return dict(recipe, key=key)


def contents(launcher_id):
    return [content(key) for key in CONTENTS if CONTENTS[key]['launcher'] == launcher_id]


def game_id(key):
    """The association's game identity: `standalone:<content>`, never a library game."""
    return 'standalone:' + key


def content_of(game_id_value):
    if not isinstance(game_id_value, str) or not game_id_value.startswith('standalone:'):
        raise ValueError(tr('Contenu de client autonome inconnu', 'Unknown standalone client content'))
    return content(game_id_value[len('standalone:'):])
