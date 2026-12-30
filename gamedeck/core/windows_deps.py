"""Windows prerequisites bundled with games — Steam's "first launch" step.

Repacks and GOG/itch builds often ship `_CommonRedist`, `Redist`, `DirectX`... folders.
Steam runs these once before the first launch ("Installation des composants requis").
GameDeck detects them in the install folder and runs them silently with the game's own
runner/prefix (Wine, Proton or UMU). Native Linux games are never touched.

Only well-known installers with documented silent switches are run; unknown .exe files
are ignored. A failing installer never blocks the game: it is reported and the launch
goes on, as Steam does.
"""
import hashlib
import os
import re
from pathlib import Path

REDIST_DIRS = re.compile(r'^(_?commonredist|_?redist(ributables?)?|directx|dx9|vcredist|dotnet|prerequisites|_?installers?|support)$', re.I)
# (pattern, silent args, priority: lower runs first)
KNOWN = [
    (re.compile(r'^dxsetup\.exe$', re.I), ['/silent'], 10),
    (re.compile(r'^(vc_?redist|vcredist)[^/]*\.exe$', re.I), ['/q', '/norestart'], 20),
    (re.compile(r'^(dotnetfx|ndp)[^/]*\.exe$', re.I), ['/q', '/norestart'], 30),
    (re.compile(r'^oalinst\.exe$', re.I), ['/s'], 40),
    (re.compile(r'^(physx|xnafx)[^/]*\.msi$', re.I), ['/qn'], 50),
]
MAX_DIRS = 4000
# The redistributable of Visual C++ 2005 is an IExpress package: it knows « /Q » and answers anything else
# with a box « Command line option syntax error. Type Command /? for Help. » that waits for a keyboard. Seen on a
# console (Call of Duty: Modern Warfare 2, `Redist/vcredist_x86.exe`, 2,7 Mo): the first
# launch stayed on that box. The package is recognised by the name of its extractor in its first mebibyte.
IEXPRESS, IEXPRESS_HEAD, IEXPRESS_ARGS = b'wextract', 1024 * 1024, ['/Q']
MAX_TIMES = 8


def is_iexpress(path):
    """True for a self-extractor made with IExpress (bounded read, never through a link)."""
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NONBLOCK', 0))
    except OSError:
        return False
    try:
        import stat
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return False
        head = b''
        while len(head) < IEXPRESS_HEAD:
            chunk = os.read(fd, IEXPRESS_HEAD - len(head))
            if not chunk:
                break
            head += chunk
    except OSError:
        return False
    finally:
        os.close(fd)
    return head[:2] == b'MZ' and IEXPRESS in head.lower()
WINDOWS_RUNNERS = {'wine', 'proton', 'umu'}

# The Steam-home helper runs as the Decky user and cannot read the root-owned
# state. The backend hands it the *non-secret* fields it needs through a user-readable plan.
# Allowlist by construction so a secret (API key, token) can never leak into it.
PLAN_FIELDS = ('id', 'runner', 'install_dir', 'executable', 'prefix', 'compat_tool',
               'umu_gameid', 'store', 'installer_msi', 'windows_deps_signature',
               'title')   # The preparation notice says which game; a title is not a secret


def build_plan(game, auto, compat_tool=None):
    """Return the user-readable prerequisite plan for ``game`` (non-secret fields only)."""
    g = {k: game.get(k) for k in PLAN_FIELDS if game.get(k) is not None}
    if compat_tool:
        # The tool the launcher really starts the game with. A game whose stored tool is the default one, and
        # that GameDeck starts with another (see `proton_generation`), had its prerequisites installed with the first.
        g['compat_tool'] = str(compat_tool)
    return {'windows_deps_auto': bool(auto), 'game': g}


# BIGFOOT · SteamRIP still asked for Visual C++ after GameDeck's prerequisites; the game
# ships Unreal Engine's own installer, ``Engine/Extras/Redist/en-us/UEPrereqSetup_x64.exe`` (a WiX bundle: Visual C++
# and DirectX), which succeeded when run by hand. Looked for where Unreal puts it, at the game's root or one folder
# below, so a deep or large tree cannot hide it from the bounded walk.
UE_PREREQ = re.compile(r'^ue[0-9]?prereqsetup_x(64|86)\.exe$', re.I)
UE_ARGS, UE_PRIORITY = ['/quiet', '/norestart'], 15


def unreal_prereq(root):
    root = Path(root)
    for pattern in ('Engine/Extras/Redist/*/*.exe', '*/Engine/Extras/Redist/*/*.exe'):
        try:
            hits = sorted((p for p in root.glob(pattern) if UE_PREREQ.match(p.name) and p.is_file() and not p.is_symlink()),
                          key=lambda p: ('x64' not in p.name.lower(), str(p).lower()))
        except OSError:
            continue
        if hits:
            p = hits[0]
            return [{'name': p.name, 'path': str(p), 'args': list(UE_ARGS), 'priority': UE_PRIORITY, 'msi': False,
                     'rel': p.relative_to(root).as_posix()}]
    return []


def detect(install_dir, max_depth=4, executable=None):
    root = Path(str(install_dir or ''))
    if not root.is_dir():
        return []
    found, seen_dirs = [], 0
    base_depth = len(root.parts)
    for base, dirs, names in os.walk(root, followlinks=False):
        seen_dirs += 1
        if seen_dirs > MAX_DIRS:
            break
        depth = len(Path(base).parts) - base_depth
        # Visit known redistributable folders first so a very large game tree cannot
        # make us miss _CommonRedist/Redist merely because thousands of unrelated
        # assets were enumerated before it. File count itself is not a safe scan cap.
        dirs[:] = sorted(
            [d for d in dirs if not os.path.islink(os.path.join(base, d))],
            key=lambda d: (0 if REDIST_DIRS.match(d) else 1, d.lower()),
        )
        if depth >= max_depth:
            dirs[:] = []
        in_redist = any(REDIST_DIRS.match(p) for p in Path(base).relative_to(root).parts)
        for n in names:
            for pat, args, prio in KNOWN:
                if pat.match(n):
                    # vcredist/dxsetup are unambiguous; msi/others only inside a redist folder.
                    if prio >= 40 and not in_redist:
                        continue
                    p = Path(base) / n
                    if p.is_symlink() or not p.is_file():
                        continue
                    if prio == 20 and is_iexpress(p):
                        args = IEXPRESS_ARGS
                    found.append({'name': n, 'path': str(p), 'args': list(args), 'priority': prio,
                                  'msi': n.lower().endswith('.msi'), 'rel': p.relative_to(root).as_posix()})
                    break
    found.extend(x for x in unreal_prereq(root) if x['path'] not in {f['path'] for f in found})
    # .NET Framework 4.8 by winetricks, for the program the game starts with when Wine Mono cannot run it.
    from .dotnet_framework import item
    framework = item(root, executable)
    if framework:
        found.append(framework)
    found.sort(key=lambda x: (x['priority'], x['rel'].lower()))
    return found


def signature(items):
    h = hashlib.sha256()
    for it in items:
        try:
            st = Path(it['path']).stat()
            h.update(f"{it['rel']}\0{st.st_size}\0{st.st_mtime_ns}\n".encode())
        except OSError:
            h.update(f"{it['rel']}\0?\n".encode())
    return h.hexdigest()[:24]


# The Steam-shortcut helper runs as the Decky user. It must not write the backend's
# library.json (root-owned in root mode, and written concurrently by the backend at game
# start). Its "already done" state lives in a small per-game marker in the user's home.
def marker_path(home, game_id):
    safe = ''.join(c if c.isalnum() or c in '-_.' else '_' for c in str(game_id))[:120] or 'game'
    return Path(home) / '.local' / 'state' / 'gamedeck' / 'windows-deps' / f'{safe}.json'


def read_marker(home, game_id):
    try:
        import json
        from .user_context import active
        from .user_io import safe_read_text
        d=json.loads(safe_read_text(marker_path(home,game_id),ctx=active(),max_bytes=64*1024,encoding='utf-8'))
        return d if isinstance(d,dict) else {}
    except (OSError,ValueError,PermissionError):return {}


def write_marker(home, game_id, sig, failed):
    import json,time
    from .user_context import active
    from .user_io import safe_atomic_write
    p=marker_path(home,game_id);ctx=active()
    if ctx:ctx.ensure_dir(p.parent,0o700)
    else:p.parent.mkdir(parents=True,exist_ok=True)
    flags=os.O_RDONLY|getattr(os,'O_DIRECTORY',0)|getattr(os,'O_CLOEXEC',0)|getattr(os,'O_NOFOLLOW',0)
    dfd=os.open(str(p.parent),flags)
    try:os.fchmod(dfd,0o700)
    finally:os.close(dfd)
    # The times of the earlier preparations are kept (eight at most). A session is judged on the game's own time
    # (session_own_time), and a game prepared again after an update must not make its first launch look « played ».
    now=int(time.time());before=read_marker(home,game_id)
    ats=[int(x) for x in ((before.get('ats') if isinstance(before.get('ats'),list) else [])+[before.get('at')]) if isinstance(x,(int,float)) and not isinstance(x,bool) and 0<x<now]
    payload=json.dumps({'signature':str(sig or ''),'failed':[str(x) for x in list(failed)[:20]],'at':now,'ats':sorted(set(ats))[-MAX_TIMES:]}).encode('utf-8')
    safe_atomic_write(p,payload,0o600,ctx=ctx)
