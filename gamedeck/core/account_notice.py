"""The end of an installation says when the edition signs in to an Epic account.

33 Immortals · Online-Fix 1.1.0 has no Steam API at all. Its program is ``EOSAuthLauncher.exe``
beside ``OnlineFixEOSAuthLauncher.ini`` (``[AuthFlags]`` BasicProfile, Country): an Epic account sign-in. Nothing said so
before the player started it. The launch descriptor already gave ``account_step``; the player now reads it
too, in the message that ends the installation (downloads, notification). The catalogue cannot know it before the
download: only the package's files tell. No file is read beyond its name; no account or setting is looked at.
"""
from pathlib import Path

from .i18n import tr

ONLINE = 'Installation terminée · pour jouer en ligne : page du jeu › Options du Catalogue › « Préparer les parties en ligne » (une seule fois)'
DONE = 'Installation terminée'
EPIC = 'Installation terminée · cette édition se connecte à un compte Epic au premier lancement'
EPIC_MULTIPLAYER = 'Installation terminée · le multijoueur de cette édition passe par une connexion Epic'
NO_FIX = 'Installation terminée · édition sans correctif : le jeu demande Steam'
XBOX = 'Installation terminée · édition Microsoft Store : multijoueur par le réseau Xbox officiel, compte Microsoft requis'  # Not a network of Online-Fix's
EPIC_SPLITDECK = 'Installation terminée · le multijoueur en ligne passe par Epic ; à deux sur cette console : possible avec SplitDeck (EOS Reimagined)'
PHOTON_SPLITDECK = 'Installation terminée · peut se jouer à deux avec SplitDeck (serveur Photon local)'
TWO_SPLITDECK = 'Installation terminée · peut se jouer à deux avec SplitDeck'
MANY_SPLITDECK = 'Installation terminée · peut se jouer à plusieurs avec SplitDeck'
GOG_EDITION = 'Installation terminée · édition GOG : son multijoueur passe par GOG Galaxy, pas par Steam'
GOG_SOLO = 'Installation terminée · édition GOG'
STORE_EDITION = 'Installation terminée · édition Microsoft Store : elle ne démarre que par le Microsoft Store, une autre édition est à préférer'
_EOS_INI = 'onlinefixeosauthlauncher.ini'


def _eos_ini(install_dir):
    if not install_dir:
        return False
    root = Path(str(install_dir))
    for pattern in ('*', '*/*'):
        try:
            if any(p.name.casefold() == _EOS_INI and p.is_file() and not p.is_symlink() for p in root.glob(pattern)):
                return True
        except OSError:
            continue
    return False


def _eos_wrapper(install_dir):
    """The fix's ``OnlineFix.ini`` has an ``[EOSAuthWrapper]`` section — the
    game itself starts, its multiplayer signs in to Epic. Read bounded, never written, at most two folders down."""
    if not install_dir:
        return False
    from .launch_descriptor_notes import _EOS_WRAPPER
    from .onlinefix_compat import _read_small_bytes
    root = Path(str(install_dir))
    for pattern in ('*', '*/*'):
        try:
            for p in root.glob(pattern):
                if p.name.casefold() == 'onlinefix.ini' and _EOS_WRAPPER.search(_read_small_bytes(p)):
                    return True
        except OSError:
            continue
    return False


def _epic_profile(game):
    """Its `OnlineFix.ini` is four folders down (`ph/work/bin/x64/`),
    beyond the two folders `_eos_wrapper` reads. The Online-Fix profile (saved, or read now with its own bounded scan)
    already says it."""
    profile = game.get('onlinefix_profile')
    if not isinstance(profile, dict) or not profile.get('detected'):
        try:
            from .onlinefix_compat import detect_onlinefix
            profile = detect_onlinefix(game)
        except (OSError, ValueError, TypeError):
            return False
    return isinstance(profile, dict) and profile.get('requires_account') == 'epic'


def _xbox_profile(game):
    """A Microsoft Store (GDK) edition — its Online-Fix multiplayer goes through the Xbox network."""
    profile = game.get('onlinefix_profile')
    if not isinstance(profile, dict) or not profile.get('detected'):
        try:
            from .onlinefix_compat import detect_onlinefix
            profile = detect_onlinefix(game)
        except (OSError, ValueError, TypeError):
            return False
    return isinstance(profile, dict) and profile.get('requires_account') == 'xbox'


def _fix_missing(game):
    """The source said Online-Fix and the files hold no fix — Steam's own library only."""
    profile = game.get('onlinefix_profile')
    if not isinstance(profile, dict):
        try:
            from .onlinefix_compat import detect_onlinefix
            profile = detect_onlinefix(game)
        except (OSError, ValueError, TypeError):
            return False
    return bool(isinstance(profile, dict) and profile.get('fix_missing'))


def account(game):
    """'epic' when the installed edition starts by an Epic account sign-in, else ''."""
    if not isinstance(game, dict):
        return ''
    from .launch_descriptor_notes import account_step
    try:
        step = account_step(game.get('executable'), game.get('install_dir')) or {}
    except Exception:
        step = {}
    if step.get('kind') == 'epic' or _eos_ini(game.get('install_dir')):
        return 'epic'
    return ''


def install_done(game):
    if account(game) == 'epic':
        return tr(EPIC, 'Install complete · this edition signs in to an Epic account at first launch')
    if isinstance(game, dict) and (_epic_profile(game) or _eos_wrapper(game.get('install_dir'))):
        from .splitdeck_eos import qualified   # SplitDeck's EOS Reimagined handlers (eos-games.json)
        if qualified(game):
            return tr(EPIC_SPLITDECK, 'Install complete · online multiplayer goes through Epic; two on this console: possible with SplitDeck (EOS Reimagined)')
        return tr(EPIC_MULTIPLAYER, 'Install complete · the multiplayer of this edition goes through an Epic sign-in')
    if isinstance(game, dict) and _xbox_profile(game):
        return tr(XBOX, 'Install complete · Microsoft Store edition: multiplayer through the official Xbox network, a Microsoft account needed')
    if isinstance(game, dict) and game.get('delivered_edition') == 'gog':   # A source that delivered the GOG edition
        if game.get('multiplayer') is False:   # Nothing to say of a multiplayer it has not
            return tr(GOG_SOLO, 'Install complete · GOG edition')
        return tr(GOG_EDITION, 'Install complete · GOG edition: its multiplayer goes through GOG Galaxy, not Steam')
    if isinstance(game, dict) and game.get('delivered_edition') == 'microsoft-store':   # A Store build, without Online-Fix's Xbox profile
        return tr(STORE_EDITION, 'Install complete · Microsoft Store edition: it starts only through the Microsoft Store, prefer another edition')
    if isinstance(game, dict) and _fix_missing(game):   # after the Epic cases: those editions do carry a fix
        return tr(NO_FIX, 'Install complete · edition without its fix: the game asks for Steam')
    from .splitdeck_photon import qualified as photon   # SplitDeck 0.3.208's local Photon server (Luxon)
    if isinstance(game, dict) and photon(game):
        return tr(PHOTON_SPLITDECK, 'Install complete · can be played by two on this console with SplitDeck (local Photon server)')
    from .splitdeck_qualified import confirmed as two, more_than_two   # Confirmed by SplitDeck's players
    if isinstance(game, dict) and more_than_two(game.get('store_appid'), game.get('install_dir')):
        return tr(MANY_SPLITDECK, 'Install complete · can be played by more than two on this console with SplitDeck')
    if isinstance(game, dict) and two(game.get('store_appid'), game.get('install_dir')):
        return tr(TWO_SPLITDECK, 'Install complete · can be played by two on this console with SplitDeck')
    if isinstance(game, dict) and _community(game.get('store_appid')):   # Plutonium or CB, prepared once with the user
        return tr(ONLINE, 'Install complete · to play online: the game’s page › Catalog options › “Prepare online play” (once)')
    return tr(DONE, 'Install complete')


def _community(appid):
    """A Steam store identity Plutonium or CB plays online."""
    from .community_cb_config import BASES
    from .community_plutonium_recipe import GAMES
    return type(appid) is int and (appid in BASES or any(appid in game['appids'] for game in GAMES.values()))


__all__ = ['DONE', 'EPIC', 'ONLINE', 'EPIC_MULTIPLAYER', 'EPIC_SPLITDECK', 'GOG_EDITION', 'GOG_SOLO', 'MANY_SPLITDECK', 'NO_FIX', 'PHOTON_SPLITDECK', 'STORE_EDITION', 'TWO_SPLITDECK', 'XBOX', 'account', 'install_done']
