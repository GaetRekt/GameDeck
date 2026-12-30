"""Conservative Online-Fix compatibility for installed Windows games.

GameDeck never downloads a fix here.  It only detects unmistakable files already
present in an installed game and supplies the Wine/Proton compatibility settings
needed by those local files.  LinuxRuleZ releases are intentionally left alone:
they are already prepared for Linux by that source.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

MAX_SCAN_FILES = 12000
MAX_MARKERS = 24
MAX_CONFIG_BYTES = 2 * 1024 * 1024
PREPARE_VERSION = 6     # A lone OnlineFix.ini (left by an update from another source) is no fix · GDK builds
_PRECONFIGURED_SOURCES = ('linuxrulez', 'linux rulez')
_STRONG = {
    'onlinefix.ini', 'onlinefix.dll', 'onlinefix64.dll',
    'eosauthhooker.dll', 'eosauthhooker64.dll',
    'photonlauncher.exe', 'photon launcher.exe', 'photonbridge.dll',
}
_OVERRIDE_RULES = {
    'custom.dll': 'custom=n',
    'onlinefix.dll': 'onlinefix=n',
    'onlinefix64.dll': 'onlinefix64=n',
    'steam_api.dll': 'steam_api=n',
    'steam_api64.dll': 'steam_api64=n',
    'steamoverlay.dll': 'steamoverlay=n',
    'steamoverlay64.dll': 'steamoverlay64=n',
    'winmm.dll': 'winmm=n,b',
    'dnet.dll': 'dnet=n',
    'winhttp.dll': 'winhttp=n,b',
    'version.dll': 'version=n,b',
    'eosauthhooker.dll': 'eosauthhooker=n',
    'eosauthhooker64.dll': 'eosauthhooker64=n',
    'photonbridge.dll': 'photonbridge=n',
}
_INTERESTING = set(_OVERRIDE_RULES) | _STRONG | {
    'steam_appid.txt', 'steamclient.ini', 'steamclient64.ini',
    'eossdk-win64-shipping.dll', 'eossdk-win32-shipping.dll',
    'microsoftgame.config', 'appxmanifest.xml',     # A Microsoft Store (GDK) build
}
_PRODUCT_ID = re.compile(rb'(?im)^[ \t]*ProductId[ \t]*=[ \t]*[0-9a-z]{8,16}[ \t]*\r?$')
# Upstream OnlineFix Linux Launcher v2.7.1 applies the same compatibility tweak.
# Patch bytes, not decoded text, so an unknown/local codepage is never rewritten.
_EXTRA_PROTECTION = re.compile(
    rb'(?im)^(?P<prefix>[ \t]*ExtraProtection[ \t]*=[ \t]*)(?:true|1|yes|on)(?P<suffix>[ \t]*(?:[;#][^\r\n]*)?\r?)$'
)

_INI_APPID = re.compile(
    rb'(?im)^[ \t]*(?P<key>FakeAppId|SteamAppId|AppId|RealAppId)[ \t]*=[ \t]*(?P<value>[0-9]{1,10})[ \t]*(?:[;#][^\r\n]*)?\r?$'
)


def _read_small_bytes(path: Path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_CONFIG_BYTES:
            return b''
        return path.read_bytes()
    except OSError:
        return b''


def _onlinefix_appid(root: Path, found):
    """Mirror the fix's own Steam identity into the launch environment."""
    ini_rel=found.get('onlinefix.ini')
    if ini_rel:
        data=_read_small_bytes(root/ini_rel)
        if data and b'\x00' not in data:
            rows={}
            for m in _INI_APPID.finditer(data):
                try: rows[m.group('key').decode('ascii').casefold()]=int(m.group('value'))
                except (ValueError,UnicodeDecodeError): pass
            for key in ('fakeappid','steamappid','appid','realappid'):
                value=int(rows.get(key) or 0)
                if 0 < value <= 0xFFFFFFFF:
                    return value, f'OnlineFix.ini:{key}'
    txt_rel=found.get('steam_appid.txt')
    if txt_rel:
        raw=_read_small_bytes(root/txt_rel).strip()
        try:value=int(raw.decode('ascii'))
        except (ValueError,UnicodeDecodeError):value=0
        if 0 < value <= 0xFFFFFFFF:return value,'steam_appid.txt'
    return 0,''


def _source_hint(game):
    parts=[]
    for key in ('origin_source','source','catalog_provider','provider','release_group'):
        value=str((game or {}).get(key) or '').strip()
        if value: parts.append(value)
    return ' '.join(parts).casefold()


def _preconfigured(game):
    hint=_source_hint(game)
    return any(x in hint for x in _PRECONFIGURED_SOURCES)


def _root(game):
    raw=(game or {}).get('install_dir')
    if raw:
        p=Path(str(raw))
        if p.is_dir(): return p
    exe=(game or {}).get('executable')
    if exe:
        p=Path(str(exe)).parent
        if p.is_dir(): return p
    return None


def _scan(root: Path):
    found={};count=0
    try: root_abs=root.resolve()
    except OSError: root_abs=root.absolute()
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        safe_dirs=[]
        for name in dirs:
            p=Path(current)/name
            try:
                if not p.is_symlink(): safe_dirs.append(name)
            except OSError: pass
        dirs[:] = safe_dirs
        for name in files:
            count += 1
            if count > MAX_SCAN_FILES: return found, count, True
            low=name.casefold()
            if low not in _INTERESTING: continue
            p=Path(current)/name
            try:
                if p.is_symlink() or not p.is_file(): continue
                rel=str(p.relative_to(root_abs if root_abs == root else root))
            except (OSError,ValueError):
                try: rel=str(p.relative_to(root))
                except ValueError: rel=name
            found.setdefault(low, rel)
    return found, count, False


def _prepare_extra_protection(root: Path, found, managed: bool):
    """Disable only an already-enabled ExtraProtection key in OnlineFix.ini.

    The write is deliberately in-place (no root-owned replacement file) and only
    happens for GameDeck-managed fixes.  Unknown encodings / oversized / symlinked
    configs are left untouched.
    """
    out={'checked':False,'changed':False,'reason':''}
    rel=found.get('onlinefix.ini')
    if not managed or not rel:
        out['reason']='preconfigured-source' if not managed else 'no-onlinefix-ini'
        return out
    path=root/rel
    try:
        if path.is_symlink() or not path.is_file():
            out['reason']='unsafe-config';return out
        size=path.stat().st_size
        if size<0 or size>MAX_CONFIG_BYTES:
            out['reason']='config-too-large';return out
        data=path.read_bytes();out['checked']=True
        # UTF-16/32 contains NULs in ASCII keys; do not risk transcoding it.
        if b'\x00' in data:
            out['reason']='unsupported-encoding';return out
        patched,n=_EXTRA_PROTECTION.subn(lambda m:m.group('prefix')+b'false'+m.group('suffix'),data,count=1)
        if not n:
            out['reason']='already-compatible-or-key-absent';return out
        with path.open('r+b') as fh:
            fh.seek(0);fh.write(patched);fh.truncate();fh.flush()
            try:os.fsync(fh.fileno())
            except OSError:pass
        out['changed']=True;out['reason']='extra-protection-disabled'
        return out
    except OSError as exc:
        out['reason']=f'config-io:{type(exc).__name__}'
        return out


_ANNOUNCED = ('origin_source','catalog_source_id','source_id','source','catalog_provider','provider','release_group')


def _fix_missing(game, root, found):
    """The source says Online-Fix, but the files hold no fix
    at all — Steam's own `steam_api64.dll`, a `steam_appid.txt`, nothing else. The game asks for Steam (« SteamAPI_Init()
    failed »). Said, never repaired: no file of the game is touched."""
    said=' '.join(str((game or {}).get(k) or '') for k in _ANNOUNCED).casefold().replace('-','').replace(' ','')
    if 'onlinefix' not in said or not any(n in found for n in ('steam_api.dll','steam_api64.dll')):return {}
    appid,source=_onlinefix_appid(root,found)
    return {'fix_missing':True,'requires_steam_client':True,'steam_appid':appid,'steam_appid_source':source}


def _detect(game, *, prepare=False):
    runner=str((game or {}).get('runner') or '').casefold()
    root=_root(game)
    base={'detected':False,'managed':False,'variant':'','markers':[],'dll_overrides':[],
          'requires_steam':False,'steam_appid':0,'steam_appid_source':'','multiplayer_ready':False,
          'missing_runtime':[],'preconfigured_source':_preconfigured(game),'scan_truncated':False,
          'prepare_version':PREPARE_VERSION if prepare else 0}
    if runner not in {'wine','proton','umu'} or root is None:return base
    found, scanned, truncated=_scan(root)
    # ATLYSS updated from Online-Fix to a SteamRIP build: the update took the fix's
    # libraries away and left `OnlineFix.ini`, and the game was still started as an Online-Fix one (Steam 480,
    # « runtime incomplet »). The settings file without the fix's library is what an earlier source left: it is not read.
    # Only when the game now comes from another source: a release of Online-Fix itself, or of unknown origin, that lacks
    # its library is still said to be incomplete.
    origin=str((game or {}).get('origin_source') or '').casefold().replace('-','').replace(' ','')
    stale=[found['onlinefix.ini']] if ('onlinefix.ini' in found and not any(n in found for n in ('onlinefix.dll','onlinefix64.dll'))
                                       and origin and 'onlinefix' not in origin) else []
    if stale:found={k:v for k,v in found.items() if k!='onlinefix.ini'}
    strong=sorted(name for name in found if name in _STRONG)
    if not strong:return {**base,'scan_truncated':truncated,'scanned_files':scanned,**({'stale_markers':stale} if stale else {}),**_fix_missing(game,root,found)}
    eos=any(name.startswith('eosauthhooker') or name.startswith('eossdk-') for name in found)
    photon=any('photon' in name for name in found)
    classic=any(name.startswith('onlinefix') for name in found)
    # A Microsoft Store (GDK) build — `MicrosoftGame.Config`,
    # `appxmanifest.xml`, no Steam library, an `OnlineFix.ini` with a store `ProductId` and no Steam AppID. Its
    # multiplayer goes through the Xbox network the fix emulates, never through Steam: no « steamfix », no Steam needed.
    ini=_read_small_bytes(root/found['onlinefix.ini']) if 'onlinefix.ini' in found else b''
    gdk=bool(classic and not any(n in found for n in ('steam_api.dll','steam_api64.dll')) and (
        'microsoftgame.config' in found or 'appxmanifest.xml' in found or (_PRODUCT_ID.search(ini) and not _INI_APPID.search(ini))))
    variant='+'.join(x for x,yes in (('gdk',gdk),('steamfix',classic and not gdk),('eosfix',eos),('photon',photon)) if yes) or 'onlinefix'
    overrides=[rule for name,rule in _OVERRIDE_RULES.items() if name in found]
    markers=[found[name] for name in sorted(found)[:MAX_MARKERS]]
    appid,appid_source=_onlinefix_appid(root,found)
    # An `OnlineFix.ini` with an `[EOSAuthWrapper]` section signs in to
    # Epic Online Services for the multiplayer; without that sign-in the game waits with no window. Six editions so far:
    # the multiplayer is not « ready » from the files alone, and the profile says which account it waits for.
    from .launch_descriptor_notes import _EOS_WRAPPER
    epic=bool(classic and 'onlinefix.ini' in found and _EOS_WRAPPER.search(_read_small_bytes(root/found['onlinefix.ini'])))
    missing=[]
    if classic and not any(name in found for name in ('onlinefix.dll','onlinefix64.dll')):
        missing.append('OnlineFix.dll/OnlineFix64.dll')
    if classic and not gdk and not any(name in found for name in ('steam_api.dll','steam_api64.dll')):
        missing.append('steam_api.dll/steam_api64.dll')
    pre=_preconfigured(game);managed=not pre
    prepared=_prepare_extra_protection(root,found,managed) if prepare else {'checked':False,'changed':False,'reason':'not-requested'}
    return {'detected':True,'managed':managed,'variant':variant,'markers':markers,
            'dll_overrides':overrides,'requires_steam':not gdk,'steam_appid':appid,'steam_appid_source':appid_source,
            'multiplayer_ready':not missing and not epic,'missing_runtime':missing,'preconfigured_source':pre,
            'requires_account':'epic' if epic else 'xbox' if gdk else '','multiplayer_blocker':'epic-account' if epic else '',
            'scan_truncated':truncated,'scanned_files':scanned,'prepare_version':PREPARE_VERSION if prepare else 0,
            'config_preparation':prepared,**({'stale_markers':stale} if stale else {})}


def detect_onlinefix(game):
    """Return a JSON-safe compatibility profile; ``detected`` requires real files."""
    return _detect(game,prepare=False)


def prepare_onlinefix(game, logs=None):
    """Detect Online-Fix and perform safe local compatibility preparation."""
    profile=_detect(game,prepare=True)
    if profile.get('detected') and logs:
        try:
            prep=profile.get('config_preparation') or {}
            suffix=' · ExtraProtection=false' if prep.get('changed') else ''
            if profile.get('managed'):
                app=f" · Steam AppID={profile.get('steam_appid')}" if profile.get('steam_appid') else ''
                ready=' · fichiers runtime présents · session en ligne non vérifiée' if profile.get('multiplayer_ready') else f" · runtime incomplet: {','.join(profile.get('missing_runtime') or [])}"
                logs.add('info',f"Online-Fix préparé ({profile.get('variant')}) · overrides: {';'.join(profile.get('dll_overrides') or []) or 'aucun'}{app}{ready}{suffix}")
            else:
                logs.add('info','Online-Fix détecté · source LinuxRuleZ préconfigurée, aucun réglage GameDeck appliqué')
        except Exception:pass
    return profile


def merge_dll_overrides(existing, additions):
    """Preserve explicit user overrides and append only DLLs not already configured."""
    current=[x.strip() for x in str(existing or '').split(';') if x.strip()]
    configured=set()
    for entry in current:
        lhs=entry.split('=',1)[0]
        configured.update(x.strip().casefold() for x in lhs.split(',') if x.strip())
    for entry in additions or []:
        lhs=entry.split('=',1)[0].strip().casefold()
        if lhs and lhs not in configured:
            current.append(str(entry));configured.add(lhs)
    return ';'.join(current)


def apply_onlinefix_launch(game, env, logs=None):
    """Detect/reuse a profile and apply Wine overrides to this launch environment."""
    profile=(game or {}).get('onlinefix_profile') if isinstance((game or {}).get('onlinefix_profile'),dict) else None
    # Old saved profiles predate preparation; upgrade once on first launch.
    if (not profile or not profile.get('detected') or int(profile.get('prepare_version') or 0)<PREPARE_VERSION) and _root(game) is not None:
        profile=prepare_onlinefix(game,logs)
    elif profile is None:
        profile={'detected':False,'managed':False,'dll_overrides':[]}
    if not profile.get('detected'):return profile
    if profile.get('managed'):
        appid=int(profile.get('steam_appid') or 0)
        if appid:
            env.setdefault('SteamAppId',str(appid))
            env.setdefault('SteamGameId',str(appid))
    if profile.get('managed') and profile.get('dll_overrides'):
        env['WINEDLLOVERRIDES']=merge_dll_overrides(env.get('WINEDLLOVERRIDES',''),profile.get('dll_overrides'))
        if logs:
            try:logs.add('info',f"Online-Fix launch ({profile.get('variant')}) · WINEDLLOVERRIDES={';'.join(profile.get('dll_overrides') or [])} · SteamAppId={int(profile.get('steam_appid') or 0) or 'auto'} · runtime={'présent' if profile.get('multiplayer_ready') else 'incomplet'} · session en ligne non vérifiée")
            except Exception:pass
    elif profile.get('managed') and logs:
        try:logs.add('warning',f"Online-Fix détecté ({profile.get('variant')}) mais aucun DLL override local n'a été identifié")
        except Exception:pass
    return profile


def staged_profile(game, logs=None):
    """The game with the profile its files give now. An update that took the fix away replaces the
    profile saved before it, instead of leaving the old one in force."""
    profile=prepare_onlinefix(game,logs)
    if profile.get('detected') or profile.get('fix_missing') or (game or {}).get('onlinefix_profile'):game={**game,'onlinefix_profile':profile}   #
    if profile.get('fix_missing') and logs:logs.add('warning',f"Online-Fix annoncé, aucun correctif dans les fichiers : {game.get('title')} demandera Steam")
    if profile.get('detected') and logs:
        logs.add('info',f"Online-Fix détecté {game.get('title')}: {profile.get('variant')} · {'auto-config' if profile.get('managed') else 'source préconfigurée'}")
    return game


def refresh_saved_profile(game):
    """A saved profile older than PREPARE_VERSION is read again on the game itself before its launcher
    is written. An earlier version did it inside the script writer, which works on a copy of the game for each launch mode: ATLYSS
    (two modes) kept its Online-Fix profile of version 4 in the library after the restart."""
    profile=game.get('onlinefix_profile') if isinstance(game,dict) else None
    if isinstance(profile,dict) and int(profile.get('prepare_version') or 0)<PREPARE_VERSION and _root(game) is not None:
        game['onlinefix_profile']=prepare_onlinefix(game)
    return game
