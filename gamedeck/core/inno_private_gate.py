"""One reviewed key and optional drag, exclusively on our private X server.

No host DISPLAY, global input, download, binary patch or success inference. Unknown
setups never enter this code. The normal tracked process still has to exit with 0.
"""
import ctypes as C
import os
from pathlib import Path
import re
import time
import json


def owned_private_display(server, proc_root=Path('/proc')):
    """bwrap owns PID 1; our helper is its child and owns this Xvfb child."""
    try:
        uid=os.getuid();pid=os.getpid();init=proc_root/'1';me=proc_root/str(pid);child=proc_root/str(server.pid)
        if uid==0 or server.poll() is not None or init.stat().st_uid!=uid:return False
        if init.joinpath('comm').read_text().strip()!='bwrap':
            from .private_runtime_identity import managed_bwrap_init
            if not managed_bwrap_init(init,uid):return False
        argv=init.joinpath('cmdline').read_bytes().split(b'\0');options=argv[:argv.index(b'--')]
        if not all(flag in options for flag in (b'--unshare-pid',b'--unshare-ipc',b'--unshare-net')):return False
        if not any(options[i:i+2]==[b'--tmpfs',b'/tmp'] for i in range(len(options)-1)):return False
        def parent(p):return int(next(line.split()[1] for line in p.joinpath('status').read_text().splitlines() if line.startswith('PPid:')))
        if me.stat().st_uid!=uid or child.stat().st_uid!=uid or parent(me)!=1 or parent(child)!=pid:return False
        if child.joinpath('comm').read_text().strip()!='Xvfb':
            from .private_xvfb_identity import managed_xvfb
            if not managed_xvfb(child,uid):return False
        return all(os.readlink(init/'ns'/key)==os.readlink(me/'ns'/key)==os.readlink(child/'ns'/key) for key in ('pid','mnt','ipc','net'))
    except (OSError,ValueError,StopIteration,AttributeError):
        return False


def eligible_window(row, setup, uid, proc_root=Path('/proc')):
    if (row.get('size') != (800, 448) or row.get('name') != ''
            or row.get('class') not in (b'steam_proton\0steam_proton\0', b'setup.tmp\0setup.tmp\0')
            or row.get('mapped') != 2 or not row.get('pid')):
        return False
    try:
        p = proc_root / str(int(row['pid']))
        cmd = re.sub('/+', '/', (p / 'cmdline').read_bytes().replace(b'\0', b' ').decode(errors='replace').casefold().replace('\\', '/'))
        return (p.stat().st_uid == uid and (p / 'comm').read_text().strip().casefold() == 'setup.tmp'
                and '/verysilent' in cmd and str(setup).casefold() in cmd)
    except (OSError, ValueError):
        return False


class Attributes(C.Structure):
    _fields_ = [(n, t) for n, t in [
        ('x', C.c_int), ('y', C.c_int), ('width', C.c_int), ('height', C.c_int), ('border', C.c_int),
        ('depth', C.c_int), ('visual', C.c_void_p), ('root', C.c_ulong), ('class_', C.c_int),
        ('bit_gravity', C.c_int), ('win_gravity', C.c_int), ('backing_store', C.c_int),
        ('backing_planes', C.c_ulong), ('backing_pixel', C.c_ulong), ('save_under', C.c_int),
        ('colormap', C.c_ulong), ('map_installed', C.c_int), ('map_state', C.c_int),
        ('all_event_masks', C.c_long), ('your_event_mask', C.c_long), ('do_not_propagate_mask', C.c_long),
        ('override_redirect', C.c_int), ('screen', C.c_void_p)]]


WINDOW_SETTLE_S = 2.0


class PrivateGate:
    def __init__(self, display, cookie, setup, server):
        self.done = False;self.until = time.monotonic() + 30;self.seen = None;self.seen_at = None
        self.setup = setup;self.server = server;self.d = None;self.previous_error = None;self.error_installed = False
        # bwrap retains its PID init (helper PID 2). Verify ownership and
        # private namespaces instead of assuming that the helper itself is PID 1.
        if not owned_private_display(server):
            raise RuntimeError('Déverrouillage réservé au conteneur privé')
        x = self.x = C.CDLL('libX11.so.6');self.xt = C.CDLL('libXtst.so.6')
        D, W = C.c_void_p, C.c_ulong
        self.error_callback = C.CFUNCTYPE(C.c_int, D, D)(lambda *_: 0)
        x.XSetErrorHandler.argtypes = [C.c_void_p];x.XSetErrorHandler.restype = C.c_void_p
        self.previous_error = x.XSetErrorHandler(C.cast(self.error_callback, C.c_void_p))
        self.error_installed = True
        x.XSetAuthorization.argtypes = [C.c_char_p, C.c_int, C.c_char_p, C.c_int]
        x.XSetAuthorization(b'MIT-MAGIC-COOKIE-1', 18, cookie, len(cookie))
        x.XOpenDisplay.argtypes = [C.c_char_p];x.XOpenDisplay.restype = D
        self.d = x.XOpenDisplay(display.encode())
        if not self.d:self.close();raise RuntimeError('Affichage privé inaccessible')
        x.XDefaultRootWindow.argtypes = [D];x.XDefaultRootWindow.restype = W
        x.XQueryTree.argtypes = [D, W, C.POINTER(W), C.POINTER(W), C.POINTER(C.POINTER(W)), C.POINTER(C.c_uint)]
        x.XFetchName.argtypes = [D, W, C.POINTER(C.c_void_p)]
        x.XGetWindowAttributes.argtypes = [D, W, C.POINTER(Attributes)]
        x.XInternAtom.argtypes = [D, C.c_char_p, C.c_int];x.XInternAtom.restype = W
        x.XGetWindowProperty.argtypes = [D,W,W,C.c_long,C.c_long,C.c_int,W,C.POINTER(W),C.POINTER(C.c_int),C.POINTER(W),C.POINTER(W),C.POINTER(C.c_void_p)]
        x.XFree.argtypes = [C.c_void_p];x.XSync.argtypes = [D,C.c_int];x.XCloseDisplay.argtypes = [D]
        x.XSetInputFocus.argtypes = [D,W,C.c_int,W]
        x.XGetInputFocus.argtypes = [D,C.POINTER(W),C.POINTER(C.c_int)]
        x.XQueryKeymap.argtypes = [D,C.POINTER(C.c_ubyte)]
        x.XKeysymToKeycode.argtypes = [D,W];x.XKeysymToKeycode.restype = C.c_ubyte
        self.xt.XTestFakeKeyEvent.argtypes = [D,C.c_uint,C.c_int,W]

    def _property(self, window, name):
        t=C.c_ulong();fmt=C.c_int();n=C.c_ulong();after=C.c_ulong();p=C.c_void_p()
        self.x.XGetWindowProperty(self.d,window,self.x.XInternAtom(self.d,name,0),0,128,0,0,
                                 C.byref(t),C.byref(fmt),C.byref(n),C.byref(after),C.byref(p))
        try:
            if not p.value:return None
            if fmt.value == 32 and n.value == 1:return int(C.cast(p,C.POINTER(C.c_ulong))[0])
            if fmt.value == 8 and n.value <= 512:return C.string_at(p,n.value)
            return None
        finally:self.x.XFree(p)

    def _windows(self):
        W=C.c_ulong;root=W();parent=W();children=C.POINTER(W)();n=C.c_uint()
        result=[]
        if self.x.XQueryTree(self.d,self.x.XDefaultRootWindow(self.d),C.byref(root),C.byref(parent),C.byref(children),C.byref(n)):
            try:
                for i in range(min(n.value,256)):
                    w=int(children[i]);a=Attributes();name=C.c_void_p()
                    if not self.x.XGetWindowAttributes(self.d,w,C.byref(a)):continue
                    self.x.XFetchName(self.d,w,C.byref(name))
                    try:title=C.string_at(name).decode(errors='replace') if name.value else ''
                    finally:self.x.XFree(name)
                    result.append({'window':w,'name':title,'class':self._property(w,b'WM_CLASS'),
                                   'pid':self._property(w,b'_NET_WM_PID'),'size':(a.width,a.height),'mapped':a.map_state})
            finally:self.x.XFree(children)
        self.x.XSync(self.d,0)
        return result

    def tick(self):
        from .private_title_progress import tick_progress
        tick_progress(self)
        if self.done:
            from .private_install_menu import tick_menu
            if getattr(self, 'menu_after', 0):tick_menu(self)
            after=getattr(self,'drag_after',0)
            if after and time.monotonic()>=after:
                self.drag_after=0  # A partial/cancelled gesture is never repeated.
                if self.server.poll() is None and time.monotonic()<self.until:
                    from .private_pointer_drag import fallback_drag
                    print('Inno geste privé : '+json.dumps(fallback_drag(self),sort_keys=True),flush=True)
            return
        if self.server.poll() is not None or time.monotonic() > self.until:
            self.done=True;return
        rows=[r for r in self._windows() if eligible_window(r,self.setup,os.getuid())]
        if len(rows) != 1:self.seen=None;self.seen_at=None;return
        row=rows[0];identity=(row['window'],row['pid'])
        now = time.monotonic()
        if self.seen != identity:
            self.seen=identity;self.seen_at=now;return
        if self.seen_at is None or now-self.seen_at < WINDOW_SETTLE_S:
            return
        # Re-read all predicates immediately before the single private key pair.
        if not eligible_window(row,self.setup,os.getuid()):return
        self.done=True  # A partial pair never enables another attempt.
        from .inno_components import component_policy
        policy=component_policy(self.setup) or {}
        if policy.get('private_startup_focus_click') is True:
            from .private_cod2_startup import focus_lock
            focus_lock(self,row)
        from .private_startup_retry import send_up
        send_up(self,row)
        self.first_pair_complete=True
        self.retry_after=time.monotonic()+4.0
        self.title_progress=policy.get('private_title_progress') is True
        self.menu_after=time.monotonic()+.5 if policy.get('private_install_menu') in {'small-saga-v1','cod2-grey-v1','dodi-family-v1'} else 0
        self.drag_after=0 if policy.get('private_startup_drag') is False else time.monotonic()+1.0
        print('Inno : écran initial DODI reconnu ; touche Haut privée maintenue 2000 ms une fois',flush=True)

    def close(self):
        if self.d:
            self.x.XCloseDisplay(self.d);self.d=None
        if self.error_installed:
            self.x.XSetErrorHandler(self.previous_error);self.error_installed=False
