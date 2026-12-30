"""Bounded drag in an already verified, owned private installer display."""
import ctypes as C
import time
import json


def drag_up(x, xt, display, window, alive):
    D,W=C.c_void_p,C.c_ulong
    x.XDefaultRootWindow.argtypes=[D];x.XDefaultRootWindow.restype=W
    x.XTranslateCoordinates.argtypes=[D,W,W,C.c_int,C.c_int,C.POINTER(C.c_int),C.POINTER(C.c_int),C.POINTER(W)]
    x.XQueryPointer.argtypes=[D,W,C.POINTER(W),C.POINTER(W),C.POINTER(C.c_int),C.POINTER(C.c_int),C.POINTER(C.c_int),C.POINTER(C.c_int),C.POINTER(C.c_uint)]
    xt.XTestFakeMotionEvent.argtypes=[D,C.c_int,C.c_int,C.c_int,W]
    xt.XTestFakeButtonEvent.argtypes=[D,C.c_uint,C.c_int,W]
    root=x.XDefaultRootWindow(display);rx,ry,child=C.c_int(),C.c_int(),W()
    if not x.XTranslateCoordinates(display,window,root,400,350,C.byref(rx),C.byref(ry),C.byref(child)):
        raise RuntimeError('Position privée indisponible ; aucun glissement envoyé')
    def focused():
        focus,revert=W(),C.c_int();x.XGetInputFocus(display,C.byref(focus),C.byref(revert))
        return alive() and focus.value==window
    position={}
    def held():
        a,b=W(),W();coords=[C.c_int() for _ in range(4)];mask=C.c_uint()
        ok=x.XQueryPointer(display,root,C.byref(a),C.byref(b),*[C.byref(v) for v in coords],C.byref(mask))
        position.update(root_x=coords[0].value,root_y=coords[1].value)
        return bool(ok and mask.value & (1<<8))
    if not focused():raise RuntimeError('Focus privé perdu ; aucun glissement envoyé')
    if held():raise RuntimeError('Bouton privé déjà maintenu ; glissement refusé')
    if not xt.XTestFakeMotionEvent(display,-1,rx.value,ry.value,0):raise RuntimeError('Positionnement privé refusé')
    x.XSync(display,0)
    evidence={'window':window,'gesture':'drag-up','from':[400,350],'to':[400,80],'moves':0}
    started=time.monotonic()
    try:
        if not focused():raise RuntimeError('Focus privé perdu avant appui')
        evidence['press_return']=xt.XTestFakeButtonEvent(display,1,1,0);x.XSync(display,0)
        evidence['down_ack']=held();evidence['observed_start']=dict(position)
        if not evidence['press_return'] or not evidence['down_ack']:raise RuntimeError('Appui privé non acquitté')
        for step in range(1,11):
            if not focused():raise RuntimeError('Focus privé perdu pendant le glissement')
            if not xt.XTestFakeMotionEvent(display,-1,rx.value,ry.value-round(270*step/10),0):
                raise RuntimeError('Mouvement privé refusé')
            evidence['moves']=step;x.XSync(display,0);time.sleep(.04)
    finally:
        evidence['release_return']=xt.XTestFakeButtonEvent(display,1,0,0);x.XSync(display,0)
        evidence['up_ack']=not held();evidence['observed_end']=dict(position)
        evidence['held_ms']=round((time.monotonic()-started)*1000,1)
        print('Inno pointeur privé : '+json.dumps(evidence,sort_keys=True),flush=True)
    if not evidence['release_return'] or not evidence['up_ack']:raise RuntimeError('Relâchement privé non acquitté')
    return evidence


def fallback_drag(gate):
    from .inno_private_gate import eligible_window, owned_private_display
    from .inno_components import component_policy
    import os
    if not owned_private_display(gate.server):raise RuntimeError('Affichage privé non confirmé')
    policy=component_policy(gate.setup) or {}
    if policy.get('private_startup_gate')!='dodi-up-v1' or policy.get('private_startup_drag') is False:
        raise RuntimeError('Setup privé non reconnu ; aucun glissement envoyé')
    rows=[r for r in gate._windows() if eligible_window(r,gate.setup,os.getuid())]
    if len(rows)!=1 or (rows[0]['window'],rows[0]['pid'])!=gate.seen:return {'gesture':'skipped-window-changed'}
    row=rows[0]
    gate.x.XSetInputFocus(gate.d,row['window'],1,0);gate.x.XSync(gate.d,0)
    return drag_up(gate.x,gate.xt,gate.d,row['window'],lambda:gate.server.poll() is None)
