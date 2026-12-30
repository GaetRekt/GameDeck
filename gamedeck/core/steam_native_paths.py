import os
from pathlib import Path
from .safety import safe_id
from .path_policy import _canonical, _mount_root_reason
from .i18n import tr


LAUNCHER_NAMES={'flatpak','env','sh','bash','zsh','dash','steam','heroic','lutris','bottles','gamescope',
                'python','python3','xdg-open','umu-run','wine','wine64','proton','legendary','gogdl',
                'protontricks','itch','butler','gamemoderun','mangohud','steam-runtime','distrobox','konsole'}
# Shared wrapper applications are valid Steam shortcut targets, but they are not game
# installation roots. Treat them as launchers so adoption cannot mistake the wrapper's
# own directory for the game and later overlay a full release onto it.
SHARED_LAUNCHER_DIR_NAMES={'onlinefix linux launcher','online-fix linux launcher'}
SYSTEM_PREFIXES=('/usr','/bin','/sbin','/lib','/lib64','/etc','/var','/proc','/sys','/dev','/boot','/run/current-system','/app','/snap','/nix','/opt/steam')
HOME_CONTAINERS=('Games','Downloads','Desktop','Documents','Applications','Bureau','Téléchargements','Jeux',
                 '.local','.local/share','.local/bin','.var','.var/app','.steam','.steam/steam','.steam/root',
                 '.local/share/Steam','.local/share/Steam/steamapps','.local/share/Steam/steamapps/common',
                 'Games/Heroic','Games/Lutris','Games/GameDeck','Games/GameDeck/Installed')


def _unquote(value):
    s=str(value or '').strip()
    if len(s)>=2 and s[0]==s[-1] and s[0] in {'"', "'"}:s=s[1:-1]
    return s.replace('\\\\','\\')


def _path(value):
    raw=_unquote(value)
    if not raw or raw.startswith(('steam://','http://','https://')):return None
    try:p=Path(raw).expanduser()
    except Exception:return None
    return p if p.is_absolute() else None


def _resolved(p):
    try:return Path(os.path.realpath(str(p)))
    except Exception:return Path(str(p))


def is_launcher_executable(exe):
    exe=_resolved(exe);stem=exe.name.lower().removesuffix('.sh').removesuffix('.appimage')
    normalized=stem.replace('_','-').replace(' ','-')
    shared_wrapper=('onlinefix' in normalized or 'online-fix' in normalized) and 'launcher' in normalized
    return stem in LAUNCHER_NAMES or stem.startswith(('python3.','steam-runtime')) or shared_wrapper


def unsafe_install_root(path, home):
    p=_canonical(_resolved(path));h=_canonical(_resolved(home));s=str(p)
    if p==Path('/') or p==h or p in h.parents:return tr('racine ou dossier personnel', 'root or home folder')
    if any(s==x or s.startswith(x+'/') for x in SYSTEM_PREFIXES):return tr('dossier système', 'system folder')
    for c in HOME_CONTAINERS:
        if p==h/c:return tr(f'dossier conteneur ~/{c}', f'container folder ~/{c}')
    if p.name.lower()=='common' and p.parent.name.lower()=='steamapps':return tr('bibliothèque Steam', 'Steam library')
    if p.name.lower() in {'steamapps','steamlibrary'}:return tr('bibliothèque Steam', 'Steam library')
    # A shared launcher may contain prefixes/configuration for many games. Never allow
    # an adopted game's update to write into it (How to Fish regression).
    for node in (p,*p.parents):
        if node==h:break
        if node.name.casefold() in SHARED_LAUNCHER_DIR_NAMES:
            return tr(f'dossier de lanceur partagé ({node.name})', f'shared launcher folder ({node.name})')
    parts=p.parts;low=[x.lower() for x in parts]
    for marker in ('common','compatdata','shadercache'):
        if marker in low:
            i=low.index(marker)
            if i>0 and low[i-1]=='steamapps':return tr(f'arbre Steam steamapps/{marker}', f'Steam tree steamapps/{marker}')
    return _mount_root_reason(p)


def choose_install_root(exe, start, home):
    exe=Path(exe);cands=[]
    if start is not None:
        try:
            sr,er=_resolved(start),_resolved(exe)
            if start.is_dir() and sr in er.parents:cands.append(start)
        except OSError:pass
    cands.append(exe.parent)
    for c in cands:
        if not unsafe_install_root(c,home):return c,''
    return None,unsafe_install_root(exe.parent,home)


def adopted_game_id(app_id):return safe_id(f'adopted-steam-{int(app_id)}')
