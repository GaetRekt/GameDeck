"""A second fully released key only after the pinned splash is still visibly locked."""
import ctypes as C
import json
import os
import time


def send_up(gate, row):
    gate.x.XSetInputFocus(gate.d,row['window'],1,0)
    gate.x.XSync(gate.d,0)
    actual=C.c_ulong();revert=C.c_int();gate.x.XGetInputFocus(gate.d,C.byref(actual),C.byref(revert))
    if actual.value!=row['window']:raise RuntimeError(f"Focus privé non confirmé : attendu {row['window']}, obtenu {actual.value} ; aucune touche envoyée")
    key=gate.x.XKeysymToKeycode(gate.d,0xff52)  # XK_Up
    if not key:raise RuntimeError('Touche privée indisponible')
    def down():
        keys=(C.c_ubyte*32)();gate.x.XQueryKeymap(gate.d,keys)
        return bool(keys[key//8] & (1<<(key%8)))
    if down():raise RuntimeError('Touche privée déjà maintenue ; aucune entrée envoyée')
    if time.monotonic()+2.0>gate.until:raise RuntimeError('Délai privé insuffisant ; aucune entrée envoyée')
    started=time.monotonic();evidence={'window':row['window'],'focus':actual.value,'keycode':key,'observed_s':round(started,3),'stable_ms':round((time.monotonic()-gate.seen_at)*1000,1)}
    try:
        evidence['press_return']=gate.xt.XTestFakeKeyEvent(gate.d,key,1,0);gate.x.XSync(gate.d,0)
        evidence['down_ack']=down()
        time.sleep(2.0)  # Standalone helper: give a polling Windows reader a held key.
    finally:
        evidence['release_return']=gate.xt.XTestFakeKeyEvent(gate.d,key,0,0);gate.x.XSync(gate.d,0)
        evidence['up_ack']=not down();evidence['held_ms']=round((time.monotonic()-started)*1000,1)
        print('Inno entrée privée : '+json.dumps(evidence,sort_keys=True),flush=True)
    if not all(evidence[k] for k in ('press_return','release_return','down_ack','up_ack')):
        raise RuntimeError('Entrée privée non confirmée par X11 ; aucun succès déduit')
    return evidence


def splash_locked(gate, row):
    x=gate.x;D,W=C.c_void_p,C.c_ulong
    x.XGetImage.argtypes=[D,W,C.c_int,C.c_int,C.c_uint,C.c_uint,W,C.c_int];x.XGetImage.restype=D
    x.XGetPixel.argtypes=[D,C.c_int,C.c_int];x.XGetPixel.restype=W;x.XDestroyImage.argtypes=[D]
    image=x.XGetImage(gate.d,row['window'],0,435,800,1,W(-1),2)
    if not image:return False
    try:
        # Full red instruction band; the unlocked menu's footer is not this band.
        return all(int(x.XGetPixel(image,px,0)) & 0xffffff == 0xe51400 for px in (10,100,200,650,750,790))
    finally:x.XDestroyImage(image)


def retry_once(gate, now):
    after=getattr(gate,'retry_after',0)
    if not after or now<after or now>=gate.until or not getattr(gate,'first_pair_complete',False):return
    gate.retry_after=0  # Claim before revalidation/delivery; never repeat partial input.
    from .inno_private_gate import eligible_window, owned_private_display
    from .inno_components import component_policy
    if not owned_private_display(gate.server):raise RuntimeError('Affichage privé non confirmé')
    policy=component_policy(gate.setup) or {}
    if policy.get('allow_startup_retry') is not True:return
    rows=[r for r in gate._windows() if eligible_window(r,gate.setup,os.getuid())]
    if len(rows)!=1 or (rows[0]['window'],rows[0]['pid'])!=gate.seen or not splash_locked(gate,rows[0]):return
    print('Inno reprise privée : écran initial toujours verrouillé ; seconde paire entièrement relâchée',flush=True)
    send_up(gate,rows[0])
