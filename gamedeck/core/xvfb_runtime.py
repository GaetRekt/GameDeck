"""Version-relative entry points: private ABI for helpers, original ABI for games."""
import shlex
from pathlib import Path
from .managed_runtime_tree import MARKER
from .xvfb_assets import LOADER,BINARY,EGL_VENDORS
from .i18n import tr

SAVED='GAMEDECK_XVFB_ORIGINAL_'
LD_KEYS=('LD_LIBRARY_PATH','LD_PRELOAD','LD_AUDIT')

def entry(binary):
 text='#!/bin/sh\n'+MARKER+'\nset -e\n'
 text+='GD_RUNTIME_DIR=$(CDPATH= cd -- "${0%/*}/.." && pwd -P)\n'
 if binary=='python-helper':
  for key in LD_KEYS:
   text+='unset '+SAVED+key+' '+SAVED+key+'_SET\n'
   text+='if [ "${'+key+'+x}" = x ]; then export '+SAVED+key+'="${'+key+'}" '+SAVED+key+'_SET=1; fi\n'
 text+='unset LD_LIBRARY_PATH LD_PRELOAD LD_AUDIT\n'
 libraries='$GD_RUNTIME_DIR/rootfs/usr/lib/x86_64-linux-gnu:$GD_RUNTIME_DIR/rootfs/usr/lib:$GD_RUNTIME_DIR/python/lib'
 if binary=='Xvfb':
  text+='export LD_PRELOAD="$GD_RUNTIME_DIR/rootfs/xkb-relocation.so"\n'
  text+='export LIBGL_DRIVERS_PATH="$GD_RUNTIME_DIR/rootfs/usr/lib/x86_64-linux-gnu/dri"\n'
  # The server's GL stack stays the runtime's own: a host GPU vendor's EGL library loaded against this libc kills it.
  text+='unset __EGL_VENDOR_LIBRARY_FILENAMES\nexport __EGL_VENDOR_LIBRARY_DIRS="$GD_RUNTIME_DIR/'+EGL_VENDORS+'"\n'
  text+='export MESA_SHADER_CACHE_DIR="${GAMEDECK_XVFB_CACHE:-/tmp/gamedeck-xvfb-cache-$$}"\n'
  arguments='"$GD_RUNTIME_DIR/'+BINARY+'" -xkbdir "$GD_RUNTIME_DIR/rootfs/usr/share/X11/xkb" -fp built-ins'
 elif binary=='python-helper':arguments='"$GD_RUNTIME_DIR/python/bin/python3.13"'
 else:raise ValueError('Unknown Xvfb entry')
 return text+'exec "$GD_RUNTIME_DIR/'+LOADER+'" --library-path "'+libraries+'" '+arguments+' "$@"\n'

def wrapper(root):
 return '#!/bin/sh\n'+MARKER+'\nset -e\nGD_RUNTIME_DIR=$(CDPATH= cd -- '+shlex.quote(str(Path(root)/'current'))+' && pwd -P)\nexec "$GD_RUNTIME_DIR/bin/Xvfb" "$@"\n'

def xkb_helper():
 return '#!/tmp/runtime/usr/bin/busybox sh\nexec /tmp/runtime/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 --library-path /tmp/runtime/usr/lib/x86_64-linux-gnu:/tmp/runtime/usr/lib /tmp/runtime/usr/bin/xkbcomp "$@"\n'

def child_environment(environment):
 env=dict(environment)
 if any(SAVED+key+'_SET' in env for key in LD_KEYS):
  for key in LD_KEYS:
   if env.pop(SAVED+key+'_SET',None)=='1':env[key]=env.pop(SAVED+key,'')
   else:env.pop(key,None)
   env.pop(SAVED+key,None)
 return env

def paths(root):
 root=Path(root)
 return {'path':str(root/'bin/Xvfb'),'python':str(root/'bin/python-helper'),'runtime_root':str(root)}

def bindings(plan):
 if not plan.get('runtime_root'):return []
 root=Path(plan['runtime_root'])
 if not root.is_absolute() or root.is_symlink():raise RuntimeError(tr('Racine Xvfb privée invalide', 'Invalid private Xvfb root'))
 if plan.get('path')!=str(root/'bin/Xvfb') or plan.get('python')!=str(root/'bin/python-helper'):raise RuntimeError(tr('Versions Xvfb et Python incohérentes', 'Inconsistent Xvfb and Python versions'))
 return ['--ro-bind',str(root/'rootfs'),'/tmp/runtime']
