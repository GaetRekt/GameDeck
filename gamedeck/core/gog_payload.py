"""What a GOG installer for Linux would do to the game, read from the installer — which is never run.

A GOG installer is a MojoSetup archive: ``scripts/config.lua`` says which folders are copied and which scripts run
once they are. GameDeck copies ``data/noarch`` and runs nothing, so an installer is accepted only when a real
installation would have done nothing more to the game:

- every file belongs to ``noarch`` (the game) or to ``options`` (markers of the desktop shortcut);
- the configuration copies these folders and no other, its menu entry starts ``start.sh``, and the only commands it
  runs are scripts of the game's own ``support`` folder that touch the desktop, or ``postinst.sh``;
- ``postinst.sh`` is one of the texts GOG ships, which only join the files that had to be split; A file that
  is split is joined by GameDeck itself, the way that script does (gog_split), when the layout is the one it joins;
- the game holds a program for this processor.

Measured on a console: Broforce, Trine 2 and Project Zomboid carry three versions of the
configuration. An earlier version knew the first by its hash alone, so the two others were refused; all three have this shape.
"""
import hashlib
import re
import zipfile
from pathlib import Path
from .gog_split import LIST, split_plan
from .linux_installer import is_gog_installer
from .i18n import tr

COPIED={'noarch/*','options/desktop_icon/*','options/menu_item/*'}
_SCRIPT=r'os\.execute\("\\"" \.\. MojoSetup\.destination \.\. "/support/(?:postinst|preuninst|trust_desktop)\.sh" \.\. "\\""\)'
_DESKTOP=(r'os\.execute\("\\"" \.\. MojoSetup\.destination \.\. "/support/xdg-utils/xdg-desktop-(?:icon|menu)\\" (?:install|uninstall) " \.\. '
          r'"\\"" \.\. MojoSetup\.destination \.\. "\\"" \.\. "/\.mojosetup/gog_com\*" \.\. i \.\. "\.desktop"\)')
_ACTS=re.compile(r'\b(?:io\.popen|os\.remove|os\.rename|os\.exit|loadstring|loadfile|dofile|require)\b|\bdestination\s*=|\bpermissions\s*=')
# postinst.sh as shipped for years, then with one list of split files per DLC (Project Zomboid, 2026).
POSTINST={'6f91f1bb9bdcc33da5ec5a6279b5e727146ebf2eb83ef9d1b206364a69829756',
          '0f8d042b09fe3cd14af2d7ac230fc22274144f1293ea5fe0772a7d1049e3f848'}
SNIFFS=2000


def config_reviewed(text):
    """True when this configuration only copies the game and touches the desktop."""
    code='\n'.join(line.split('--',1)[0] for line in text.replace('\r\n','\n').split('\n'))
    copied=re.findall(r'wildcards\s*=\s*"([^"]*)"',code)
    stripped=re.findall(r'return string\.gsub\(fn, "\^([^"]*)", "", 1\), nil',code)
    if 'noarch/*' not in copied or set(copied)-COPIED or len(copied)!=code.count('Setup.File'):return False
    if sorted(stripped)!=sorted(name[:-1] for name in copied):return False
    if code.count('os.execute')!=len(re.findall(_SCRIPT,code))+len(re.findall(_DESKTOP,code)):return False
    return not _ACTS.search(code) and bool(re.search(r'commandline\s*=\s*"%0/start\.sh"',code))


def _small(zf, name):
    info=zf.getinfo(name)
    if info.file_size>65536:raise ValueError(tr('Métadonnées GOG trop grandes', 'GOG metadata too large'))
    with zf.open(info) as stream:return stream.read(65537)


def _programs(infos):
    """Files of game/ that may be a program: all of its first level, then the nearest ones named like a program."""
    top,deep=[],[]
    for info in infos:
        relative=info.filename.removeprefix('data/noarch/game/')
        if relative==info.filename or info.is_dir() or relative.endswith(('.so','.dll')):continue
        name=relative.rsplit('/',1)[-1]
        if '/' not in relative:top.append(info)
        elif '.' not in name or name.endswith(('.x86','.x86_64','.bin')):deep.append(info)
    deep.sort(key=lambda info:info.filename.count('/'))
    return top+deep[:SNIFFS]


def inspect_gog_payload(path):
    if not is_gog_installer(path):return None
    try:
        with zipfile.ZipFile(path) as zf:
            infos=zf.infolist();names={i.filename for i in infos}
            required={'data/noarch/start.sh','data/noarch/gameinfo','data/noarch/support/gog_com.shlib','scripts/config.lua'}
            if not required<=names:return None
            split=split_plan(names,{i.filename:i.file_size for i in infos},_small(zf,LIST).decode('utf-8') if LIST in names else None)
            if split is None or (split and 'data/noarch/support/postinst.sh' not in names):return None  # cut files nothing would join
            if any(i.filename.startswith('data/') and not i.is_dir() and not i.filename.startswith(('data/noarch/','data/options/')) for i in infos):return None
            if not config_reviewed(_small(zf,'scripts/config.lua').decode('utf-8')):return None
            if 'data/noarch/support/postinst.sh' in names and hashlib.sha256(_small(zf,'data/noarch/support/postinst.sh')).hexdigest() not in POSTINST:return None
            native=False
            for info in _programs(infos):
                with zf.open(info) as stream:header=stream.read(20)
                if header[:4]==b'\x7fELF' and len(header)==20 and int.from_bytes(header[18:20],'little') in {3,62}:native=True;break
            if not native:return None
            st=Path(path).stat()
            return {'format':'GOG noarch ZIP','profile':'noarch-v2-split' if split else 'noarch-v2','unpacked_bytes':sum(i.file_size for i in infos),
                    'entries':len(infos),'stat':[st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns],'split':split}
    except (OSError,ValueError,UnicodeError,KeyError,zipfile.BadZipFile):return None
