"""Byte-bound CoD2 focus repair; never called on the host X display."""
import ctypes as C
import time


# Reviewed setups built on the same DODI template (identical locked splash and grey menu).
FOCUS_CLICK_PROFILES=frozenset({'cod2-dodi-private-v2','waw-dodi-private-v1','dodi-family-v1'})


def locked_ready(gate,row):
    x=gate.x;D,W=C.c_void_p,C.c_ulong
    x.XGetImage.argtypes=[D,W,C.c_int,C.c_int,C.c_uint,C.c_uint,W,C.c_int];x.XGetImage.restype=D
    x.XGetPixel.argtypes=[D,C.c_int,C.c_int];x.XGetPixel.restype=W;x.XDestroyImage.argtypes=[D]
    image=x.XGetImage(gate.d,row['window'],0,0,800,448,W(-1),2)
    if not image:return False
    try:
        # Actual locked artwork, distinct from the unlocked Install/Exit menu.
        return all(int(x.XGetPixel(image,px,py))&0xffffff==color for px,py,color in
                   ((100,100,0x66472b),(270,135,0x140e06),(700,300,0),(790,435,0)))
    finally:x.XDestroyImage(image)


def focus_lock(gate,row):
    from .inno_private_gate import owned_private_display,eligible_window
    from .inno_components import component_policy
    import os
    policy=component_policy(gate.setup) or {}
    if (not owned_private_display(gate.server) or not eligible_window(row,gate.setup,os.getuid())
            or policy.get('id') not in FOCUS_CLICK_PROFILES or policy.get('private_startup_focus_click') is not True):
        raise RuntimeError('Focus du verrou privé non autorisé')
    # Family splashes carry per-game artwork (2018 and 2019 templates differ), so no pixel
    # signature exists; the click lands on the eligible private window's background, never a control.
    recognize=(lambda *_:True) if policy.get('family') else locked_ready
    if not recognize(gate,row):raise RuntimeError('Écran verrouillé privé non reconnu ; aucun clic')
    from .private_install_menu import click_install
    # Its mouse-down enters a move loop; release restores its child TListView.
    result=click_install(gate,row,point=(700,300),recognize=recognize)
    time.sleep(.35)
    print('Inno : clic de focus privé relâché avant Haut',flush=True)
    return result
