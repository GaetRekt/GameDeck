"""Two facts the launch descriptor did not give.

, We Were Here Forever: the program GameDeck chose, ``EOSAuthLauncher.exe``, opens an Epic account sign-in
before the game; a program beside GameDeck could not know it would stop there. ``account_step`` says so, read from
the chosen program's name only: no account, token or setting is read or returned.

, Mycopunk: ``last_start`` stayed empty before, during and after a launch through a launcher written the day
before. ``launcher.trace`` tells whether the launcher in place writes the exit record at all, under which key, and
whether that key is the one GameDeck reads for this game — the three ways a start leaves no ``last_start``.
"""
import re
from pathlib import Path
from .i18n import tr

ACCOUNT_PROGRAMS = {'eosauthlauncher.exe': 'epic'}
_KEY = re.compile(r"^GD_RT_KEY=(?:'([^'\n]*)'|([^\s'\n]+))$", re.M)


def _fix_epic_launcher(install_dir):
    """A fix that ships ``OnlineFixLauncher.ini`` with its
    ``Launcher.exe`` (« Epic Games Launcher Helper ») needs the Epic launcher and an account, whatever program GameDeck
    starts. Looked for at the game's root and one folder below; the file is only found, never read."""
    if not install_dir:
        return None
    root = Path(str(install_dir))
    for pattern in ('OnlineFixLauncher.ini', '*/OnlineFixLauncher.ini'):
        try:
            for ini in root.glob(pattern):
                if ini.is_file() and not ini.is_symlink():
                    launcher = next((p for p in ini.parent.iterdir() if p.name.casefold() == 'launcher.exe' and p.is_file()), None)
                    if launcher is not None:
                        return launcher
        except OSError:
            continue
    return None


ACCOUNT_HOSTS = {'epicgames.com': 'epic'}


def asked_hosts(path):
    """The hosts of the web pages this game asked to open, noted by the
    launcher's page opener (host only, never the address). ``(epoch, host)``, newest last."""
    from .user_io import safe_read_text
    try:
        text = safe_read_text(Path(path), max_bytes=70_000, errors='replace')
    except (OSError, ValueError):
        return []
    rows = []
    for line in text.splitlines()[-200:]:
        when, _, host = line.partition('\t')
        if when.isdigit() and host:
            rows.append((int(when), host.strip()[:120]))
    return rows


def _asked_account(hosts):
    for when, host in reversed(hosts or []):
        for suffix, kind in ACCOUNT_HOSTS.items():
            if host == suffix or host.endswith('.' + suffix):
                return {'kind': kind, 'program': '', 'per_player': True, 'source': 'web-page', 'host': host, 'asked_at': when,
                        'reason': tr('le jeu a demandé une page de connexion Epic au lancement', 'the game asked for an Epic sign-in page at launch')}
    return None


def account_step(executable, install_dir=None, hosts=None):
    kind = ACCOUNT_PROGRAMS.get(Path(str(executable or '')).name.casefold())
    if kind:
        return {'kind': kind, 'program': Path(str(executable)).name, 'per_player': True,
                'reason': tr('le programme choisi ouvre une connexion de compte avant le jeu', 'the chosen program opens an account sign-in before the game')}
    launcher = _fix_epic_launcher(install_dir)
    if launcher is not None:
        return {'kind': 'epic', 'program': launcher.name, 'per_player': True, 'source': 'OnlineFixLauncher.ini',
                'reason': tr('le correctif fournit un lanceur Epic : le lanceur Epic et un compte sont demandés', 'the fix comes with an Epic launcher: the Epic launcher and an account are needed')}
    return _asked_account(hosts)


def launcher_trace(script, key):
    """Whether the launcher at ``script`` records its exit, and under which key."""
    from .user_io import safe_read_text
    try:
        text = safe_read_text(Path(script), max_bytes=256 * 1024, errors='replace')
        written = int(Path(script).stat().st_mtime)
    except (OSError, ValueError):
        return {'records_exit': False, 'keys': [], 'key_matches': False, 'written_at': 0}
    keys = sorted({a or b for a, b in _KEY.findall(text)})
    records = 'trap gd_finish EXIT' in text and 'launch-$GD_RT_KEY.last' in text
    return {'records_exit': records, 'keys': keys[:8], 'key_matches': bool(records and key in keys), 'written_at': written}


_EOS_WRAPPER = re.compile(rb'(?im)^[ \t]*\[[ \t]*EOSAuthWrapper[ \t]*\][ \t]*\r?$')


def eos_auth_wrapper(game):
    """The fix's ``OnlineFix.ini`` has an ``[EOSAuthWrapper]``
    section, so the game signs in to Epic Online Services through the fix. Read from the file the saved profile names
    (bounded, never written); False for any other game."""
    from .onlinefix_compat import _read_small_bytes, _root
    profile = game.get('onlinefix_profile') if isinstance(game, dict) and isinstance(game.get('onlinefix_profile'), dict) else {}
    root = _root(game) if profile.get('detected') else None
    if root is None:
        return False
    for rel in profile.get('markers') or []:
        path = Path(rel) if isinstance(rel, str) else None
        if path is not None and path.name.casefold() == 'onlinefix.ini' and not path.is_absolute() and '..' not in path.parts:
            return bool(_EOS_WRAPPER.search(_read_small_bytes(root / path)))
    return False


NO_WINDOW = 'Le jeu tourne depuis plus de 3 minutes sans avoir ouvert de fenêtre. S’il reste sur l’écran de chargement, le quitter depuis le menu de Steam.'
EOS_WRAPPER = ('Ce correctif passe par Epic Online Services (EOSAuthWrapper) : s’il reste sur l’écran de chargement sans fenêtre, '
               'la connexion EOS ne se fait sans doute pas.')
NO_WINDOW_EN = 'The game has been running for more than 3 minutes without opening a window. If it stays on the loading screen, quit it from the Steam menu.'
EOS_WRAPPER_EN = ('This fix goes through Epic Online Services (EOSAuthWrapper): if it stays on the loading screen without a window, '
                  'the EOS sign-in probably does not happen.')


def no_window_hint(game):
    """What the card says of a game that runs without a window; the EOS sentence for an edition that has one."""
    said = tr(NO_WINDOW, NO_WINDOW_EN)
    return f'{said} {tr(EOS_WRAPPER, EOS_WRAPPER_EN)}' if eos_auth_wrapper(game) else said


__all__ = ['account_step', 'eos_auth_wrapper', 'launcher_trace', 'no_window_hint']
