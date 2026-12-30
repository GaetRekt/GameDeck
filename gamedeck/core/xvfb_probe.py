"""Authenticated X11/XTest/GLX readiness; never emit any input."""
import ctypes as C
import os
import sys
from pathlib import Path

def client():
 x=C.CDLL('libX11.so.6');xt=C.CDLL('libXtst.so.6')
 x.XOpenDisplay.argtypes=[C.c_char_p];x.XOpenDisplay.restype=C.c_void_p
 x.XCloseDisplay.argtypes=[C.c_void_p]
 d=x.XOpenDisplay(None)
 if not d:raise RuntimeError('Client X11 privé inaccessible')
 try:
  x.XQueryExtension.argtypes=[C.c_void_p,C.c_char_p,*([C.POINTER(C.c_int)]*3)]
  for name in (b'XTEST',b'GLX',b'RANDR',b'MIT-SHM'):
   values=[C.c_int() for _ in range(3)]
   if not x.XQueryExtension(d,name,*map(C.byref,values)):raise RuntimeError('Extension X11 absente : '+name.decode())
  xt.XTestQueryExtension.argtypes=[C.c_void_p,*([C.POINTER(C.c_int)]*4)]
  if not xt.XTestQueryExtension(d,*[C.byref(C.c_int()) for _ in range(4)]):raise RuntimeError('Client XTest indisponible')
  print('gamedeck-xvfb-ready',flush=True)
 finally:x.XCloseDisplay(d)

def probe(manager,plan,bwrap):
 from .managed_runtime_tree import run_probe
 from .installer_display import display_command
 from .xvfb_runtime import paths,bindings
 from .i18n import tr   # not at the top: this file also runs as a script, before its package is set
 command=[plan['python'],str(Path(__file__).resolve()),'--client']
 wrapped=display_command(command,manager.home,runtime=plan)
 result=run_probe(manager,[bwrap,'--die-with-parent','--unshare-user','--unshare-pid','--unshare-ipc','--unshare-net',
  '--ro-bind','/','/','--dev','/dev','--proc','/proc','--tmpfs','/tmp',*(bindings(plan) if plan.get('runtime_root') else []),'--',*wrapped])
 if result!='gamedeck-xvfb-ready':raise RuntimeError(tr('Sonde fonctionnelle Xvfb invalide', 'Invalid Xvfb functional probe'))

if __name__=='__main__':
 if not __package__:
  sys.path.insert(0,str(Path(__file__).resolve().parents[2]));__package__='gamedeck.core'
 if sys.argv[1:]!=['--client']:raise SystemExit('Private Xvfb client only')
 client()
