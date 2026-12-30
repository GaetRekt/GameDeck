"""Private loader invocation, with no ABI/environment changes for Steam or games."""
import shlex
from pathlib import Path
from .managed_runtime_tree import MARKER,run_probe
from .i18n import tr

VERSION='0.12.0'
LOADER='libc6/payload/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2'
BINARY='bubblewrap/payload/usr/bin/bwrap'

def command(root,names):
 root=Path(root)
 libraries=':'.join(str(root/name/'payload/usr/lib/x86_64-linux-gnu') for name in names)
 return [str(root/LOADER),'--library-path',libraries,str(root/BINARY)]

def probe_bundle(manager,root,names):
 cmd=command(root,names)
 version=run_probe(manager,[*cmd,'--version'])
 if version!='bubblewrap '+VERSION:raise RuntimeError(tr('Version Bubblewrap inattendue', 'Unexpected Bubblewrap version'))
 # A version string alone does not prove that user namespaces are available.
 run_probe(manager,[*cmd,'--die-with-parent','--unshare-user','--unshare-pid','--unshare-ipc','--unshare-net',
   '--ro-bind','/','/','--proc','/proc','--dev','/dev','--tmpfs','/tmp','--','/bin/true'])

def wrapper(root,names):
 root=Path(root)
 text='#!/bin/sh\n'+MARKER+'\nset -e\n'
 text+='GD_RUNTIME_DIR=$(CDPATH= cd -- '+shlex.quote(str(root/'current'))+' && pwd -P)\n'
 for key in ('LD_LIBRARY_PATH','LD_PRELOAD','LD_AUDIT'):
  text+='if [ "${'+key+'+x}" = x ]; then set -- --setenv '+key+' "${'+key+'}" "$@"; fi\n'
 text+='unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH\n'
 libraries=':'.join('$GD_RUNTIME_DIR/'+name+'/payload/usr/lib/x86_64-linux-gnu' for name in names)
 return text+'exec "$GD_RUNTIME_DIR/'+LOADER+'" --library-path "'+libraries+'" "$GD_RUNTIME_DIR/'+BINARY+'" "$@"\n'
