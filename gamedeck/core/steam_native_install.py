"""Read-only discovery and validation of native Steam installations.

Native Steam linking is intentionally manifest-driven: GameDeck never guesses an install
folder from a title and never rewrites Steam's appmanifest.  The manifest is only used to
prove that AppID X owns steamapps/common/<installdir> before GameDeck records a link or
allows an in-place GameDeck update.
"""
from pathlib import Path
import re

from .steam_libraries import steam_library_paths
from .safety import safe_id
from .i18n import tr

_PAIR_RE = re.compile(r'"([^"\\]+)"\s+"((?:[^"\\]|\\.)*)"')
_MAX_MANIFEST = 2 * 1024 * 1024


def _decode(value):
    return str(value or '').replace('\\\\', '\\').replace('\\"', '"')


def _library_roots(home):
    home = Path(home)
    candidates = [
        *[Path(x).expanduser() for x in steam_library_paths(home)],
        home / '.local/share/Steam',
        home / '.steam/steam',
        home / '.steam/root',
        home / '.var/app/com.valvesoftware.Steam/.local/share/Steam',
    ]
    out=[];seen=set()
    for root in candidates:
        # libraryfolders.vdf normally stores the library root. Accept a historical
        # steamapps path as input too, but normalize it back to the library root.
        if root.name.casefold() == 'steamapps':
            root = root.parent
        try:key=str(root.resolve(strict=False))
        except OSError:key=str(root)
        if key in seen:continue
        seen.add(key);out.append(root)
    return out


def _read_manifest(path):
    try:
        if not path.is_file() or path.stat().st_size > _MAX_MANIFEST:return {}
        text=path.read_text(encoding='utf-8',errors='replace')
    except OSError:return {}
    out={}
    for key,value in _PAIR_RE.findall(text):
        # appmanifest top-level keys are unique for the fields used below. Keep the
        # first occurrence so nested depot values cannot override them accidentally.
        out.setdefault(key.casefold(), _decode(value))
    return out


def native_steam_install(home, app_id):
    try:aid=int(app_id or 0)
    except (TypeError,ValueError):aid=0
    if aid <= 0 or aid >= 0x80000000:
        return {'ok':False,'installed':False,'error':tr('Ce jeu Steam n’est pas reconnu', 'This Steam game is not recognised')}
    for library in _library_roots(home):
        steamapps=library/'steamapps';manifest=steamapps/f'appmanifest_{aid}.acf'
        doc=_read_manifest(manifest)
        if not doc:continue
        try:manifest_id=int(doc.get('appid') or 0)
        except (TypeError,ValueError):manifest_id=0
        if manifest_id and manifest_id != aid:continue
        folder=str(doc.get('installdir') or '').strip()
        # installdir is a single directory name in Valve manifests. Reject paths so a
        # malformed/tampered ACF can never make GameDeck escape steamapps/common.
        if not folder or folder in {'.','..'} or '/' in folder or '\\' in folder or '\x00' in folder:
            return {'ok':False,'installed':False,'error':tr('Manifest Steam invalide : installdir non sûr', 'Invalid Steam manifest: unsafe installdir'),'manifest':str(manifest)}
        common=steamapps/'common';install=common/folder
        present=install.is_dir()
        update_safe=False
        if present:
            try:
                common_real=common.resolve(strict=True);install_real=install.resolve(strict=True)
                update_safe=not install.is_symlink() and (install_real.parent==common_real or common_real in install_real.parents)
            except OSError:update_safe=False
        return {
            'ok':True,'installed':present,'steam_appid':aid,'store_appid':aid,
            'title':str(doc.get('name') or '')[:240],
            'install_dir':str(install),'manifest':str(manifest),'library_root':str(library),
            'buildid':str(doc.get('buildid') or '')[:80],
            'state_flags':str(doc.get('stateflags') or '')[:32],
            'update_safe':bool(update_safe),
        }
    return {'ok':True,'installed':False,'steam_appid':aid,'store_appid':aid,'reason':'manifest-not-found'}


def native_steam_game_id(app_id):
    return safe_id(f'steam-native-{int(app_id)}')


def native_update_target_matches(home, game, target):
    """Re-prove the exact native Steam install root before every external update."""
    if not game or not game.get('steam_native_link'):return False
    try:aid=int(game.get('steam_appid') or game.get('store_appid') or 0)
    except (TypeError,ValueError):return False
    status=native_steam_install(home,aid)
    if not status.get('ok') or not status.get('installed') or not status.get('update_safe'):return False
    try:
        expected=Path(str(status.get('install_dir') or '')).expanduser().resolve(strict=True)
        recorded=Path(str(game.get('install_dir') or '')).expanduser().resolve(strict=True)
        actual=Path(target).expanduser().resolve(strict=True)
    except OSError:return False
    return expected==recorded==actual
