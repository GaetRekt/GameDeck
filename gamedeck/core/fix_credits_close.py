"""A fix's small « Credits » box, hidden behind its game in Game Mode, is closed like its OK button.

Kebab Chefs and CUFFBUST (Online-Fix) stayed on Steam's spinner or the
game's animation at their first start. A box titled « Credits » (281×115, class ``steam_app_480``) waited behind the
game for Enter; a controller cannot press it, and gamescope did not bring it forward. The same box was also seen
smaller (212×120, closed with Enter at a keyboard).

The launcher GameDeck writes starts this watcher beside the game, for four minutes at most. A top-level window titled
exactly « Credits », small or declared a dialog (a message box, not a game window; gamescope stretches what it shows), that accepts ``WM_DELETE_WINDOW`` and belongs to the
game's own processes (or whose process cannot be seen, inside a container) is asked to close through ICCCM's
``WM_DELETE_WINDOW``: Wine turns it into the box's own close, which a one-button message box answers like OK. When the box ignores that request (or cannot take it), an earlier version does what closed
it by hand on a console (Tribes of Midgard): gamescope is asked to show it, one click lands on its OK button,
and gamescope's property is given back. Nothing else on the display is touched. It ends with the launcher.

The game's window carried no ``STEAM_GAME`` — the
property Steam's overlay normally puts on a game's windows, by which gamescope ties a window to the shortcut it
launched — and at a first start Steam's loading screen stayed in front of a running game for over a minute. For a
launch started from a non-Steam shortcut (``SteamGameId`` above 32 bits), the watcher sets ``STEAM_GAME`` to the
shortcut's AppID on this launch's own top-level windows that have none; it keeps looking (one window list every two
seconds) for up to 15 minutes while no window was claimed, one more minute after the first.

From that same window list, a launch that has
shown no window after three minutes is told once (``launch_no_window``): the state of its game process in the log, and
the Epic card's file says the game has no window.

Standalone on purpose: started with ``python3 -I`` from the launcher, it imports nothing from GameDeck.
"""
import ctypes as C
import os
import sys
import time

try:   # Inside GameDeck's package, and as a script started with `python3 -I` by the launcher
    from . import epic_activation_log as epic_log
    from . import launch_no_window as no_window
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import epic_activation_log as epic_log
    import launch_no_window as no_window

TITLE = 'Credits'
MAX_W, MAX_H = 700, 420
SECONDS = 240
PERIOD = 1.0
LOG_EVERY = 5.0
MAX_CLOSED = 2
CHECK_S = 3.0
CLAIM_EVERY = 2.0
CLAIM_SECONDS = 900
CLAIM_AFTER_FIRST = 60
CLAIM_MIN_W, CLAIM_MIN_H = 160, 120


def shortcut_appid(environ=os.environ):
    """The AppID gamescope knows a non-Steam shortcut by (``SteamGameId`` >> 32), or 0 when this launch did not come
    from a shortcut: a Steam game has its overlay, and a launch without Steam keeps the fix's own AppID."""
    try:
        game = int(environ.get('SteamGameId') or 0)
    except ValueError:
        return 0
    return game >> 32 if game > 0xFFFFFFFF else 0


def claimable(row, scope, proc='/proc'):
    """A top-level window of this launch, shown, of a game's size, without ``STEAM_GAME``."""
    pid = int(row.get('pid') or 0)
    return (bool(row.get('mapped')) and not row.get('steam_game') and pid > 1
            and int(row.get('width') or 0) >= CLAIM_MIN_W and int(row.get('height') or 0) >= CLAIM_MIN_H
            and any(descends_from(pid, owner, proc) for owner in scope))


def shown(row, scope, proc='/proc'):
    """A shown top-level window of a game's size that may be this launch's: its process is this launch's, or
    cannot be seen here (another namespace, no ``_NET_WM_PID``). Counting too many only keeps the watcher silent."""
    pid = int(row.get('pid') or 0)
    if not row.get('mapped') or int(row.get('width') or 0) < CLAIM_MIN_W or int(row.get('height') or 0) < CLAIM_MIN_H:
        return False
    return pid <= 1 or not all(descends_from(pid, owner, proc) is False for owner in scope)


class _Attr(C.Structure):
    _fields_ = [('x', C.c_int), ('y', C.c_int), ('width', C.c_int), ('height', C.c_int), ('border_width', C.c_int),
                ('depth', C.c_int), ('visual', C.c_void_p), ('root', C.c_ulong), ('class_', C.c_int),
                ('bit_gravity', C.c_int), ('win_gravity', C.c_int), ('backing_store', C.c_int),
                ('backing_planes', C.c_ulong), ('backing_pixel', C.c_ulong), ('save_under', C.c_int),
                ('colormap', C.c_ulong), ('map_installed', C.c_int), ('map_state', C.c_int),
                ('all_event_masks', C.c_long), ('your_event_mask', C.c_long), ('do_not_propagate_mask', C.c_long),
                ('override_redirect', C.c_int), ('screen', C.c_void_p)]


class _ClientMessage(C.Structure):
    _fields_ = [('type', C.c_int), ('serial', C.c_ulong), ('send_event', C.c_int), ('display', C.c_void_p),
                ('window', C.c_ulong), ('message_type', C.c_ulong), ('format', C.c_int), ('l', C.c_long * 5)]


def descends_from(pid, ancestor, proc='/proc'):
    """True when ``pid`` is ``ancestor`` or below it; None when ``pid`` is not visible here (another namespace)."""
    seen = 0
    while pid > 1 and seen < 64:
        if pid == ancestor:
            return True
        try:
            with open(f'{proc}/{pid}/stat', 'rb') as f:
                stat = f.read(4096).decode(errors='replace')
        except OSError:
            return None if seen == 0 else False
        try:
            pid = int(stat[stat.rindex(')') + 2:].split()[1])
        except (ValueError, IndexError):
            return False
        seen += 1
    return pid == ancestor


def _ppid(pid, proc='/proc'):
    try:
        with open(f'{proc}/{pid}/stat', 'rb') as f:
            stat = f.read(4096).decode(errors='replace')
        return int(stat[stat.rindex(')') + 2:].split()[1])
    except (OSError, ValueError, IndexError):
        return 0


def launch_scope(parent, proc='/proc'):
    """The processes this launch owns: the launcher's own tree, and, when Steam started it, the tree of Steam's
    ``reaper SteamLaunch`` that wraps this one launch (Grocery Store Simulator's game process was the
    launcher's sibling under that reaper once an intermediate Wine process had exited)."""
    scope = (parent,)
    above = _ppid(parent, proc)
    if above > 1:
        try:
            with open(f'{proc}/{above}/cmdline', 'rb') as f:
                argv = f.read(4096).split(b'\0')
        except OSError:
            argv = []
        if argv and os.path.basename(argv[0]) == b'reaper' and b'SteamLaunch' in argv:
            scope = (parent, above)
    return scope


def refusal(window, parent, proc='/proc'):
    """'' when ``window`` is a fix's Credits box of this game, else why not.
    ``window``: {'title', 'width', 'height', 'mapped', 'closable', 'pid', 'dialog'}."""
    if window.get('title') != TITLE:
        return 'title'
    if not window.get('mapped'):
        return 'not-mapped'
    small = 0 < int(window.get('width') or 0) <= MAX_W and 0 < int(window.get('height') or 0) <= MAX_H
    if not (small or window.get('dialog')):   # gamescope stretches a window it shows; a dialog stays one
        return 'too-large'
    pid = int(window.get('pid') or 0)
    scope = parent if isinstance(parent, tuple) else (parent,)
    if pid and all(descends_from(pid, owner, proc) is False for owner in scope):
        return 'other-process'
    return ''


def eligible(window, parent, proc='/proc'):
    return not refusal(window, parent, proc)


class Display:
    def __init__(self):
        x = self.x = C.CDLL('libX11.so.6')
        D, W = C.c_void_p, C.c_ulong
        self.handler = C.CFUNCTYPE(C.c_int, D, D)(lambda *_: 0)
        x.XSetErrorHandler.argtypes = [C.c_void_p]
        x.XSetErrorHandler(C.cast(self.handler, C.c_void_p))
        x.XOpenDisplay.argtypes = [C.c_char_p]; x.XOpenDisplay.restype = D
        self.d = x.XOpenDisplay(None)
        if not self.d:
            raise OSError('no display')
        x.XDefaultRootWindow.argtypes = [D]; x.XDefaultRootWindow.restype = W
        x.XInternAtom.argtypes = [D, C.c_char_p, C.c_int]; x.XInternAtom.restype = W
        x.XQueryTree.argtypes = [D, W, C.POINTER(W), C.POINTER(W), C.POINTER(C.POINTER(W)), C.POINTER(C.c_uint)]
        x.XGetWindowProperty.argtypes = [D, W, W, C.c_long, C.c_long, C.c_int, W, C.POINTER(W), C.POINTER(C.c_int),
                                         C.POINTER(W), C.POINTER(W), C.POINTER(C.c_void_p)]
        x.XGetWindowAttributes.argtypes = [D, W, C.POINTER(_Attr)]
        x.XSendEvent.argtypes = [D, W, C.c_int, C.c_long, C.c_void_p]
        x.XFree.argtypes = [C.c_void_p]; x.XSync.argtypes = [D, C.c_int]; x.XCloseDisplay.argtypes = [D]
        self.root = x.XDefaultRootWindow(self.d)
        self.protocols = x.XInternAtom(self.d, b'WM_PROTOCOLS', 0)
        self.delete = x.XInternAtom(self.d, b'WM_DELETE_WINDOW', 0)
        self.dialog = x.XInternAtom(self.d, b'_NET_WM_WINDOW_TYPE_DIALOG', 0)

    def _prop(self, window, name, limit=128):
        t = C.c_ulong(); f = C.c_int(); n = C.c_ulong(); after = C.c_ulong(); p = C.c_void_p()
        atom = self.x.XInternAtom(self.d, name, 0)
        if self.x.XGetWindowProperty(self.d, window, atom, 0, limit, 0, 0, C.byref(t), C.byref(f), C.byref(n),
                                     C.byref(after), C.byref(p)) != 0 or not p.value:
            return None
        try:
            if f.value == 8:
                return C.string_at(p, min(n.value, 512))
            if f.value == 32:
                return [int(C.cast(p, C.POINTER(C.c_ulong))[i]) for i in range(min(n.value, 32))]
            return None
        finally:
            self.x.XFree(p)

    def windows(self):
        root = C.c_ulong(); parent = C.c_ulong(); children = C.POINTER(C.c_ulong)(); count = C.c_uint()
        rows = []
        if not self.x.XQueryTree(self.d, self.root, C.byref(root), C.byref(parent), C.byref(children), C.byref(count)):
            return rows
        try:
            ids = [int(children[i]) for i in range(min(count.value, 512))]
        finally:
            self.x.XFree(children)
        for window in ids:
            attr = _Attr()
            if not self.x.XGetWindowAttributes(self.d, window, C.byref(attr)):
                continue
            raw = self._prop(window, b'_NET_WM_NAME') or self._prop(window, b'WM_NAME') or b''
            title = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else ''
            if title != TITLE:
                continue
            pid = (self._prop(window, b'_NET_WM_PID') or [0])[0]
            kinds = self._prop(window, b'_NET_WM_WINDOW_TYPE') or []
            rows.append({'window': window, 'title': title, 'width': attr.width, 'height': attr.height,
                         'mapped': attr.map_state == 2, 'pid': pid,
                         'dialog': self.dialog in kinds or bool(self._prop(window, b'WM_TRANSIENT_FOR')),
                         'closable': self.delete in (self._prop(window, b'WM_PROTOCOLS') or [])})
        return rows

    def top_level(self):
        """Every top-level window with its size, process and whether it carries ``STEAM_GAME``."""
        root = C.c_ulong(); parent = C.c_ulong(); children = C.POINTER(C.c_ulong)(); count = C.c_uint()
        rows = []
        if not self.x.XQueryTree(self.d, self.root, C.byref(root), C.byref(parent), C.byref(children), C.byref(count)):
            return rows
        try:
            ids = [int(children[i]) for i in range(min(count.value, 512))]
        finally:
            self.x.XFree(children)
        for window in ids:
            attr = _Attr()
            if not self.x.XGetWindowAttributes(self.d, window, C.byref(attr)):
                continue
            rows.append({'window': window, 'width': attr.width, 'height': attr.height, 'mapped': attr.map_state == 2,
                         'pid': (self._prop(window, b'_NET_WM_PID') or [0])[0],
                         'steam_game': bool(self._prop(window, b'STEAM_GAME'))})
        return rows

    def set_steam_game(self, window, appid):
        x, D, W = self.x, C.c_void_p, C.c_ulong
        x.XChangeProperty.argtypes = [D, W, W, W, C.c_int, C.c_int, C.c_void_p, C.c_int]
        value = C.c_ulong(int(appid) & 0xFFFFFFFF)
        x.XChangeProperty(self.d, window, x.XInternAtom(self.d, b'STEAM_GAME', 0), 6, 32, 0, C.byref(value), 1)
        x.XSync(self.d, 0)
        return True

    def close(self, window):
        event = _ClientMessage(33, 0, 1, self.d, window, self.protocols, 32, (C.c_long * 5)(self.delete, 0, 0, 0, 0))
        sent = self.x.XSendEvent(self.d, window, 0, 0, C.byref(event))
        self.x.XSync(self.d, 0)
        return bool(sent)

    def click_ok(self, row, settle=0.4):
        """What closed Tribes of Midgard's box on a console — gamescope shows it
        (``GAMESCOPECTRL_BASELAYER_WINDOW`` set to it), one click on its OK button (bottom centre of a one-button box:
        140,81 on 281×102), then the property is given back as it was."""
        try:
            xt = C.CDLL('libXtst.so.6')
        except OSError:
            return False
        x, D, W = self.x, C.c_void_p, C.c_ulong
        x.XChangeProperty.argtypes = [D, W, W, W, C.c_int, C.c_int, C.c_void_p, C.c_int]
        x.XDeleteProperty.argtypes = [D, W, W]; x.XRaiseWindow.argtypes = [D, W]
        x.XTranslateCoordinates.argtypes = [D, W, W, C.c_int, C.c_int, C.POINTER(C.c_int), C.POINTER(C.c_int), C.POINTER(W)]
        xt.XTestFakeMotionEvent.argtypes = [D, C.c_int, C.c_int, C.c_int, W]
        xt.XTestFakeButtonEvent.argtypes = [D, C.c_uint, C.c_int, W]
        atom = x.XInternAtom(self.d, b'GAMESCOPECTRL_BASELAYER_WINDOW', 0)
        before = self._prop(self.root, b'GAMESCOPECTRL_BASELAYER_WINDOW')
        window = C.c_ulong(row['window'])
        try:
            x.XChangeProperty(self.d, self.root, atom, 6, 32, 0, C.byref(window), 1)
            x.XRaiseWindow(self.d, row['window']); x.XSync(self.d, 0)
            time.sleep(settle)
            px, py, child = C.c_int(), C.c_int(), C.c_ulong()
            if not x.XTranslateCoordinates(self.d, row['window'], self.root, int(row['width']) // 2,
                                           max(1, int(row['height']) - 21), C.byref(px), C.byref(py), C.byref(child)):
                return False
            xt.XTestFakeMotionEvent(self.d, -1, px.value, py.value, 0); x.XSync(self.d, 0)
            time.sleep(0.1)
            xt.XTestFakeButtonEvent(self.d, 1, 1, 0); xt.XTestFakeButtonEvent(self.d, 1, 0, 0); x.XSync(self.d, 0)
            time.sleep(settle)
            return True
        finally:
            if before:
                value = C.c_ulong(before[0]); x.XChangeProperty(self.d, self.root, atom, 6, 32, 0, C.byref(value), 1)
            else:
                x.XDeleteProperty(self.d, self.root, atom)
            x.XSync(self.d, 0)

    def end(self):
        self.x.XCloseDisplay(self.d)


def _note(log, text):
    if not log:
        return
    try:
        fd = os.open(log, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        with os.fdopen(fd, 'a') as out:
            out.write(f'{int(time.time())}\t{text}\n')
    except OSError:
        pass


def _gone(screen, window, sleep):
    for _ in range(int(CHECK_S / PERIOD) + 1):
        sleep(PERIOD)
        if all(r['window'] != window or not r['mapped'] for r in screen.windows()):
            return True
    return False


def _no_window(rows, scope, log, sign_in, handed, now, proc='/proc'):
    """Once ``no_window.AFTER`` seconds passed with none of this launch's windows shown, the state of
    its game process is noted, and the Epic card's file says the game has no window (an Epic sign-in already handed
    there is kept). Returns (done, when to look again); never raises, so the watcher's other duties go on."""
    try:
        if any(shown(row, scope, proc) for row in rows):
            return True, now
        state = no_window.look(epic_log.launch_pids(scope, proc), proc)
        if not isinstance(state, dict):
            return False, now + state
        _note(log, no_window.line(state))
        if sign_in and not handed and epic_log.drop(no_window.MARK, sign_in):
            handed.add(no_window.MARK)
        return True, now
    except Exception:
        return True, now


def watch(parent, seconds=SECONDS, log='', display=Display, alive=None, sleep=time.sleep, clock=time.monotonic, proc='/proc'):
    alive = alive or (lambda: os.path.exists(f'/proc/{parent}'))
    try:
        screen = display()
    except OSError:
        _note(log, f'watch-no-display\t{os.environ.get("DISPLAY", "")}')
        return 0
    scope = launch_scope(parent)
    _note(log, f'watch-start\t{os.environ.get("DISPLAY", "")}\tparent {parent}\tscope {",".join(map(str, scope))}')   # A launch that ran it says so
    closed, done, handed, started, next_scan = 0, set(), set(), time.time(), 0.0
    sign_in = os.environ.get('GD_SIGN_IN', '')
    appid = shortcut_appid() if hasattr(screen, 'top_level') else 0
    claimed, first_claim, next_claim = set(), None, 0.0
    try:
        until = clock() + seconds
        claim_until = clock() + CLAIM_SECONDS
        quiet_done, quiet_at = False, clock() + no_window.AFTER
        while alive():
            now = clock()
            claiming = appid and now < claim_until and not (first_claim is not None and now > first_claim + CLAIM_AFTER_FIRST)
            if now >= until and not claiming:
                break
            if claiming and now >= next_claim:   # Windows gamescope cannot tie to the shortcut
                next_claim = now + CLAIM_EVERY
                rows = screen.top_level()
                for row in rows:
                    if row['window'] not in claimed and claimable(row, scope, proc):
                        claimed.add(row['window'])
                        screen.set_steam_game(row['window'], appid)
                        first_claim = now if first_claim is None else first_claim
                        _note(log, f'steam-game-set\t{row["width"]}x{row["height"]}\tpid {row["pid"]}')
                if not quiet_done and first_claim is None and now >= quiet_at:   # A game without any window
                    quiet_done, quiet_at = _no_window(rows, scope, log, sign_in, handed, now, proc)
            if now >= until:
                sleep(CLAIM_EVERY)
                continue
            if sign_in and clock() >= next_scan:   # An Epic activation the game only logs
                next_scan = clock() + LOG_EVERY
                url = epic_log.scan(scope, started - 5, sign_in, handed)
                if url:
                    _note(log, 'epic-wait-hidden-from-log' if url == epic_log.HIDDEN else 'epic-activation-from-log')
            for row in (screen.windows() if closed < MAX_CLOSED else ()):
                if row['window'] in done:
                    continue
                done.add(row['window'])
                size = f'{row["width"]}x{row["height"]}'
                why = refusal(row, scope)
                if why:
                    _note(log, f'credits-ignored\t{why}\t{size}\tpid {row["pid"] or "?"}')
                    continue
                closed += 1
                how, gone = 'close', False
                if row.get('closable') and screen.close(row['window']):
                    gone = _gone(screen, row['window'], sleep)
                if not gone and screen.click_ok(row):   # The box ignored the request, or cannot take it
                    how, gone = 'click', _gone(screen, row['window'], sleep)
                state = 'credits-closed' if gone else 'credits-still-open'
                _note(log, f'{state}\t{how}\t{size}\tdialog {int(bool(row.get("dialog")))}\tclosable {int(bool(row.get("closable")))}\tpid {row["pid"] or "?"}')
            sleep(PERIOD)
    finally:
        screen.end()
    return closed


def main(argv):
    args = dict(zip(argv[1::2], argv[2::2]))
    try:
        parent = int(args.get('--parent') or 0)
    except ValueError:
        return 0
    if parent <= 1 or not os.environ.get('DISPLAY'):
        return 0
    watch(parent, min(SECONDS, int(args.get('--seconds') or SECONDS)), args.get('--log') or '')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
