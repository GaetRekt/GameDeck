"""One Install click on the fingerprinted setup menu, in its owned X server."""
import ctypes as C
import os
import time


# The family's menu template paints its tiles in one accent of the Windows « Metro » palette, chosen per repack.
# Measured on a console: steel (Call of Duty 2), red (Small Saga), green (Metal Gear — the setup
# waited on its menu for ever). The other accents of that palette are accepted on the same grounds, unmeasured.
METRO = (0xa4c400, 0x60a917, 0x008a00, 0x00aba9, 0x1ba1e2, 0x0050ef, 0x6a00ff, 0xaa00ff, 0xf472d0, 0xd80073,
         0xa20025, 0xe51400, 0xfa6800, 0xf0a30a, 0xe3c800, 0x825a2c, 0x6d8764, 0x647687, 0x76608a, 0x87794e)


def menu_ready(gate, row):
    x, d = gate.x, gate.d
    D, W = C.c_void_p, C.c_ulong
    x.XGetImage.argtypes = [D, W, C.c_int, C.c_int, C.c_uint, C.c_uint, W, C.c_int]
    x.XGetImage.restype = D
    x.XGetPixel.argtypes = [D, C.c_int, C.c_int]; x.XGetPixel.restype = W
    x.XDestroyImage.argtypes = [D]
    image = x.XGetImage(d, row['window'], 270, 160, 41, 11, W(-1), 2)
    if not image:
        return False
    try:
        # Measured on the pinned setup's Install tile, away from icon/text.
        # The family accepts either measured Install tile; a reviewed setup keeps its single colour.
        colors={'small-saga-v1':(0xe51400,),'cod2-grey-v1':(0x647687,),'dodi-family-v1':METRO}.get(getattr(gate,'menu_profile','small-saga-v1'),())
        seen={int(x.XGetPixel(image, px, py)) & 0xffffff for px, py in ((0, 10), (40, 10), (40, 0))}
        return len(seen) == 1 and next(iter(seen)) in colors
    finally:
        x.XDestroyImage(image)


def click_install(gate, row, *, point=(270,170), recognize=None):
    recognize = recognize or menu_ready
    x, xt, d = gate.x, gate.xt, gate.d
    D, W = C.c_void_p, C.c_ulong
    x.XTranslateCoordinates.argtypes = [D,W,W,C.c_int,C.c_int,C.POINTER(C.c_int),C.POINTER(C.c_int),C.POINTER(W)]
    x.XQueryPointer.argtypes = [D,W,C.POINTER(W),C.POINTER(W),C.POINTER(C.c_int),C.POINTER(C.c_int),C.POINTER(C.c_int),C.POINTER(C.c_int),C.POINTER(C.c_uint)]
    xt.XTestFakeMotionEvent.argtypes = [D,C.c_int,C.c_int,C.c_int,W]
    xt.XTestFakeButtonEvent.argtypes = [D,C.c_uint,C.c_int,W]
    root = x.XDefaultRootWindow(d); rx, ry, child = C.c_int(), C.c_int(), W()
    if not x.XTranslateCoordinates(d,row['window'],root,*point,C.byref(rx),C.byref(ry),C.byref(child)) or not (0 <= rx.value < 1280 and 0 <= ry.value < 720):
        raise RuntimeError('Bouton Installer privé hors écran ; aucun clic')
    def pointer():
        a,b=W(),W(); coords=[C.c_int() for _ in range(4)]; mask=C.c_uint()
        ok=x.XQueryPointer(d,root,C.byref(a),C.byref(b),*[C.byref(v) for v in coords],C.byref(mask))
        return bool(ok), b.value, mask.value
    ok, _, mask = pointer()
    if not ok or mask & 0x1f00:raise RuntimeError('Pointeur privé occupé ; aucun clic')
    if not xt.XTestFakeMotionEvent(d,-1,rx.value,ry.value,0):raise RuntimeError('Pointeur privé refusé')
    x.XSync(d,0)
    ok, child, mask = pointer()
    if not ok or child != row['window'] or mask & 0x1f00 or not recognize(gate,row):
        raise RuntimeError('Cible Installer privée non confirmée ; aucun clic')
    try:
        if not xt.XTestFakeButtonEvent(d,1,1,0):raise RuntimeError('Appui Installer privé refusé')
        x.XSync(d,0)
        if not pointer()[2] & 256:raise RuntimeError('Appui Installer privé non acquitté')
        time.sleep(.12)
    finally:
        released=xt.XTestFakeButtonEvent(d,1,0,0); x.XSync(d,0)
    if not released or pointer()[2] & 256:raise RuntimeError('Relâchement Installer privé non confirmé')
    return {'menu':'install-clicked','window':row['window'],'position':[rx.value,ry.value]}


def advance(gate):
    from .inno_private_gate import eligible_window, owned_private_display
    from .inno_components import component_policy
    if not owned_private_display(gate.server):raise RuntimeError('Affichage privé non confirmé')
    rows=[r for r in gate._windows() if eligible_window(r,gate.setup,os.getuid())]
    if len(rows)!=1 or (rows[0]['window'],rows[0]['pid'])!=gate.seen:
        return {'menu':'window-changed'}
    policy=component_policy(gate.setup) or {}
    gate.menu_profile=policy.get('private_install_menu')
    if gate.menu_profile not in {'small-saga-v1','cod2-grey-v1','dodi-family-v1'}:raise RuntimeError('Menu privé non autorisé')
    if not menu_ready(gate,rows[0]):return {'menu':'not-visible'}
    # Claim before a potentially partial delivery; never repeat the click.
    gate.menu_finished=True
    return click_install(gate,rows[0])


def tick_menu(gate):
    now=time.monotonic()
    if getattr(gate,'menu_finished',False) or now >= gate.until or now < getattr(gate,'menu_after',0):return
    gate.menu_after=now+.5
    result=advance(gate)
    if result['menu']!='not-visible':
        import json
        print('Inno menu privé : '+json.dumps(result,sort_keys=True),flush=True)
    if result['menu']=='install-clicked':gate.drag_after=0
    elif result['menu']=='not-visible':
        from .private_startup_retry import retry_once
        retry_once(gate,now)
