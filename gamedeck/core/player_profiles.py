"""The player's name is chosen in GameDeck, and the games that ask for one no longer ask.

Measured on a console. At their first launch Call of Duty 4 and World at War open
« Create Player Profile » / « Create Online Profile », a box that waits for a name typed on a keyboard. They do not
when a profile already stands where they keep theirs: a folder of the profile's name and a file `active.txt` that
holds that name, without an end of line —

    Call of Duty 4        <program's folder>/players/profiles/
    Call of Duty 2        <program's folder>/main/players/
    World at War          <prefix>/…/AppData/Local/Activision/CoDWaW/players/profiles/
    Call of Duty 4 by CB Launcher (CoD4X)    <association's prefix>/…/AppData/Local/CallofDuty4MW/players/profiles/

— and both then start at their menu. The name shown to the other players is the line `seta name "…"` of the
profile's multiplayer settings; a profile the game made by itself holds « Unknown Soldier » there.

So, before one of these games starts: when no profile is active, one is made under the chosen name; and the name of
the active profile's settings is set to it — always when the name was chosen in GameDeck's settings, and only in
place of the name every player gets when it was not (the name Steam shows is then used: a name someone chose in the
game is never replaced on a guess). A profile is never renamed nor removed, a settings file keeps every other line,
and nothing is followed outside the game's own folder or prefix. Plutonium's games take the name of the Plutonium
account: nothing is done for them.
"""
import itertools
import json
import os
import re
import stat
import unicodedata
from pathlib import Path

NAME = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9_.-]{1,13})[A-Za-z0-9]')      # three to fifteen, as a game takes on its command line
SAID = 'Pseudo : 3 à 15 lettres sans accent, chiffres, « _ », « - » ou « . » ; une lettre ou un chiffre au début et à la fin.'
SAID_EN = 'Player name: 3 to 15 unaccented letters, digits, « _ », « - » or « . »; a letter or a digit at the start and at the end.'
EVERYONE = ('', 'unknown soldier', 'unnamedplayer', 'unnamed player', 'player')   # the names a game gives every player
LINE = re.compile(rb'^(seta name ")([^"\r\n]{0,64})(")', re.M)
MAX_CONFIG, MAX_ACTIVE, MAX_PROFILES, MAX_USERS = 1024 * 1024, 256, 64, 8
# program (without its case) -> where its profiles stand, and the settings files that hold the shown name
BESIDE = {'iw3sp': ('players/profiles', ('config_mp.cfg',)), 'iw3mp': ('players/profiles', ('config_mp.cfg',)),
          'cod2sp_s': ('main/players', ('config_mp.cfg',)), 'cod2mp_s': ('main/players', ('config_mp.cfg',))}
PROFILE = {'codwaw': ('AppData/Local/Activision/CoDWaW/players/profiles', ('config.cfg', 'config_mp.cfg')),
           'codwawmp': ('AppData/Local/Activision/CoDWaW/players/profiles', ('config.cfg', 'config_mp.cfg'))}
ASSOCIATION = ('AppData/Local/CallofDuty4MW', 'players/profiles', ('config_mp.cfg',))   # CoD4X, once its client has run
STATE = '.local/state/gamedeck/player-name.json'


def clean(name):
    """The name as it may be used, or '' when it is not one."""
    return name if isinstance(name, str) and NAME.fullmatch(name) else ''


def from_shown(shown, account_id=0):
    """One usable word from the name Steam shows: letters without their accents, digits, « _ », « - », « . »;
    « Joueur » and four digits when fewer than three characters are left."""
    plain = unicodedata.normalize('NFKD', shown if isinstance(shown, str) else '')[:256]
    word = re.sub(r'[^A-Za-z0-9_.-]', '', re.sub(r'\s+', '_', plain.strip()))[:15].strip('_.-')
    return word if clean(word) else 'Joueur%04d' % (int(account_id) % 10000 if isinstance(account_id, int) else 0)


def _inside(path, root):
    try:
        root = os.path.realpath(root)
        return bool(root) and os.path.commonpath([os.path.realpath(path), root]) == root
    except (OSError, ValueError):
        return False


def places(game):
    """`[(profiles folder, settings files, the folder that must already be there)]` for the programs of this game."""
    if not isinstance(game, dict) or not isinstance(game.get('executable'), str):
        return []
    exe, install, prefix = (str(game.get(key) or '') for key in ('executable', 'install_dir', 'prefix'))
    program, out = Path(exe).stem.casefold(), []
    if program in BESIDE and exe.startswith('/'):
        beside = Path(exe).parent
        if beside.is_dir() and (not install or _inside(beside, install)):
            out.append((beside / BESIDE[program][0], BESIDE[program][1], beside))
    if program in PROFILE and prefix.startswith('/'):
        local = Path(prefix) / 'pfx/drive_c/users/steamuser/AppData/Local'
        if local.is_dir() and _inside(local, prefix):
            out.append((Path(prefix) / 'pfx/drive_c/users/steamuser' / PROFILE[program][0], PROFILE[program][1], local))
    return out


def association_place(prefix):
    """The same for CoD4X in the prefix of a CB Launcher association: only once its client has made its own folder."""
    home = Path(str(prefix or '')) / 'pfx/drive_c/users/steamuser' / ASSOCIATION[0]
    return [(home / ASSOCIATION[1], ASSOCIATION[2], home)] if str(prefix or '').startswith('/') and home.is_dir() and _inside(home, prefix) else []


def _small(path, limit):
    """The bytes of an ordinary file of at most `limit` bytes, never through a link; None otherwise."""
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NONBLOCK', 0))
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            return None
        return os.read(fd, limit + 1)[:limit]
    except OSError:
        return None
    finally:
        os.close(fd)


def _write(path, data, ctx):
    from .user_io import safe_atomic_write
    safe_atomic_write(path, data, 0o644, ctx=ctx)


def _folder(path, ctx):
    if ctx:
        ctx.ensure_dir(path, 0o755)
    else:
        path.mkdir(parents=True, exist_ok=True)


def _profiles(root):
    try:
        with os.scandir(root) as entries:
            # The bound stops the walk itself, not only the result.
            return sorted(entry.name for entry in itertools.islice(entries, MAX_PROFILES * 4) if entry.is_dir(follow_symlinks=False))[:MAX_PROFILES]
    except OSError:
        return []


def active(root):
    """The name of the profile the game will open, '' when it will ask for one."""
    raw = _small(Path(root) / 'active.txt', MAX_ACTIVE)
    try:
        name = raw.decode('utf-8').strip() if raw else ''
    except UnicodeDecodeError:
        return ''
    return name if name and '/' not in name and '\\' not in name and name not in ('.', '..') and name in _profiles(root) else ''


def _named(path, name, explicit, ctx):
    """Sets the shown name in one settings file. Returns 'named', 'kept' or ''."""
    data = _small(path, MAX_CONFIG)
    if data is None:
        if os.path.lexists(path):
            return ''                                    # a link, a folder, a file too large: left alone
        _write(path, b'seta name "' + name.encode('ascii') + b'"\n', ctx)
        return 'named'
    found = LINE.search(data)
    if not found:
        if not explicit:
            return 'kept'
        _write(path, data + (b'' if data.endswith(b'\n') or not data else b'\n') + b'seta name "' + name.encode('ascii') + b'"\n', ctx)
        return 'named'
    now = found.group(2).decode('latin-1')
    if now == name or not (explicit or now.strip().casefold() in EVERYONE):
        return 'kept'
    _write(path, data[:found.start(2)] + name.encode('ascii') + data[found.end(2):], ctx)
    return 'named'


def ensure_place(place, name, explicit, ctx=None, folder=''):
    """One place: the profile made when none is active, the shown name set. Returns what was done, in words.

    `folder`: the profile already active where the same game also reads its profiles (see `kin`); a new profile takes
    that name, so that the game finds a single one."""
    root, configs, needed = place
    done = []
    name = clean(name)
    # Where the profiles stand must lead nowhere else, whether it exists yet or not (a link anywhere on the way).
    if not name or not Path(needed).is_dir() or Path(root).is_symlink() or not _inside(root, needed):
        return done
    profile = active(root)
    if not profile:
        known = _profiles(root)
        want = clean(folder) or name
        profile = next((have for have in known if have.casefold() == want.casefold()), '') or (known[0] if len(known) == 1 else want)
        if not _inside(Path(root) / profile, needed):
            return done
        _folder(Path(root) / profile, ctx)
        _write(Path(root) / 'active.txt', profile.encode('utf-8'), ctx)
        done.append('profile')
    for config in configs:
        if _named(Path(root) / profile / config, name, explicit, ctx) == 'named':
            done.append(config)
    return done


def ensure(game, name, explicit, ctx=None, home=None):
    """Every place of this game. Never raises; `[]` for a game that keeps no such profile."""
    done = []
    try:
        folder = kin(game, home) if home else ''
        for place in places(game):
            done += ensure_place(place, name, explicit, ctx, folder)
        from .bo4_player_name import ensure as bo4    # Black Ops 4 through CB keeps it in project-bo4.json
        done += bo4(game, name, explicit, home)
    except Exception:
        return done
    return done


def ensure_association(prefix, name, explicit, ctx=None, folder=''):
    done = []
    try:
        for place in association_place(prefix):
            done += ensure_place(place, name, explicit, ctx, folder)
    except Exception:
        return done
    return done


# CoD4X, Call of Duty 4 through CB Launcher, reads the profiles of the base game's folder as well as those of its own
# (`ASSOCIATION`), and asks « Select Profile » as soon as it sees two names — a menu that does not read the pad.
# Measured on a console: an earlier version had made a profile under the Steam name in
# the game's folder while CoD4X had its own (« gamedeck »); with a single name it started at its menu.
COD4 = ('iw3mp', 'iw3sp')
ASSOCIATIONS = '.local/share/gamedeck/tools/community-cb-associations'


def association_roots(home):
    """CoD4X's profile folders in every CB Launcher association prefix of this user (at most eight)."""
    try:
        base = Path(str(home)) / ASSOCIATIONS
        rows = sorted(entry.name for entry in os.scandir(base) if entry.is_dir(follow_symlinks=False))[:8]
    except OSError:
        return []
    out = []
    for pid in rows:
        for root, _configs, needed in association_place(base / pid / 'prefix'):
            if _inside(root, base):
                out.append(root)
    return out


def kin(game, home):
    """The profile already active in a CoD4X association, for Call of Duty 4: the name a new profile of the game takes."""
    try:
        if not isinstance(game, dict) or Path(str(game.get('executable') or '')).stem.casefold() not in COD4:
            return ''
        return next((name for name in (active(root) for root in association_roots(home)) if clean(name)), '')
    except Exception:
        return ''


def base_active(games):
    """The profile already active in the folder of an installed Call of Duty 4: the name CoD4X's own profile takes."""
    for game in games or ():
        if isinstance(game, dict) and Path(str(game.get('executable') or '')).stem.casefold() in COD4:
            for root, _configs, _needed in places(game):
                name = active(root)
                if clean(name):
                    return name
    return ''


# ------------------------------------------------------------------------------------------- the name that is kept

def read_state(home):
    """`{'name', 'explicit', 'auto'}` as the backend last wrote it for the launch helper; empty when it never did."""
    raw = _small(Path(home) / STATE, 4096)
    try:
        data = json.loads(raw) if raw else None
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {'name': clean(data.get('name')), 'explicit': data.get('explicit') is True, 'auto': clean(data.get('auto'))}


def write_state(home, chosen, auto, ctx=None):
    """Keeps the chosen name (settings) and the one drawn from Steam's; returns the state. The file is the user's."""
    chosen, auto = clean(chosen), clean(auto)
    state = {'name': chosen or auto, 'explicit': bool(chosen), 'auto': auto}
    path = Path(home) / STATE
    _folder(path.parent, ctx)
    from .user_io import safe_atomic_write
    safe_atomic_write(path, json.dumps(state).encode('utf-8'), 0o600, ctx=ctx)
    return state
