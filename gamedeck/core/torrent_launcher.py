"""Safe package-launcher discovery shared by torrent analysis and YSI finalization."""
from pathlib import Path

from .safety import is_within
from .launcher_choice import settle_launchers  # noqa: F401 — offered to the analysis with the other launcher rules

COMMON_NATIVE_WRAPPERS=('start','start.sh','run','run.sh','launch','launch.sh')
BAD_LAUNCHER_DIRS={'__installer','installer','redist','_redist','redistributables','directx','prereq','prerequisites','_commonredist','support','backup','tracy'}  # A BACKUP copy is never the game
# `DevTools/bin/DyingLightGame_x64_rwe.exe` (Techland's tools, beside
# `Editor_DevTools_x64_rwe.exe`) tied at 70 with the game, `ph/work/bin/x64/DyingLightGame_x64_rwdi.exe`, and was offered
# first. A program under a tools folder goes down; the one beside an Online-Fix's own files goes up.
DEV_TOOL_DIRS={'devtools','editor','editors','sdk','modsdk','devkit','tools'}
FIX_FILES=('OnlineFix64.dll','OnlineFix.dll','OnlineFix.ini')


def scriptish(path):
    try:
        p=Path(path)
        if p.is_symlink() or not p.is_file() or p.stat().st_size>2*1024*1024:return False
        with p.open('rb') as fh:return fh.read(256).startswith(b'#!')
    except OSError:return False


def preferred_native_wrapper(root,declared=''):
    root=Path(root)
    if not root.is_dir():return None
    raw=str(declared or '').replace('\\','/').strip().lstrip('./').lstrip('/');names=[]
    if raw and '..' not in Path(raw).parts and not Path(raw).is_absolute():names.append(raw)
    names.extend(x for x in COMMON_NATIVE_WRAPPERS if x not in names)
    for base in (root,root/'game'):
        for name in names:
            p=base/name
            if is_within(p,root) and scriptish(p):return p
    return None


def launcher_adjust(rel,name,size,kind,bad_re,secondary_re,folder=None):
    if kind not in {'windows-executable','native-executable','portable','script'}:return 0
    relp=Path(rel);parts=[x.casefold() for x in relp.parts];stem=Path(name).stem.casefold();delta=0
    if any(x in BAD_LAUNCHER_DIRS for x in parts[:-1]) or bad_re.search(stem):delta-=90
    if secondary_re.search(stem):delta-=18
    if any(x in DEV_TOOL_DIRS for x in parts[:-1]):delta-=40
    try:
        if folder is not None and any((folder/f).is_file() for f in FIX_FILES):delta+=20
    except OSError:pass
    low='/'.join(parts)
    if '/binaries/win64/' in '/'+low+'/' or '/binaries/win32/' in '/'+low+'/':delta+=25
    if size>=64*1024*1024:delta+=12
    elif size>=16*1024*1024:delta+=6
    norm=lambda v:''.join(x for x in str(v or '').casefold() if x.isalnum())
    top=norm(parts[0]) if len(parts)>1 else '';exe=norm(stem)
    if len(top)>=4 and (exe==top or exe.startswith(top)):delta+=25
    if 'shipping' in stem:delta+=8
    if kind=='script' and name.casefold() in COMMON_NATIVE_WRAPPERS:delta+=35
    return delta
