"""Audited CB3.6.2 data adapter; no launch, download, or base-library mutation."""
from pathlib import Path
from .community_profiles import regular_inside
from .i18n import tr

VERSION='3.6.2'
ASSET_URL='https://github.com/CBServers/cb-launcher/releases/download/v3.6.2/cb-launcher.exe'
ASSET_SIZE=3968816
ASSET_SHA256='2458437bed02cc9e26c789c98521be0a7392e9b421ff7b95da1dc3002c407c37'
# Official v3.6.2 game_config.cpp. Numeric IDs come from the verified PC catalogue.
BASES={
 2620:('cod1','cod1','CoDMP.exe'),2630:('cod2','cod2x','CoD2MP_s.exe'),
 7940:('cod4','cod4x','iw3mp.exe'),10180:('mw2','iw4x','iw4mp.exe'),
 10090:('waw','t4','CoDWaWmp.exe'),42700:('bo1','t5','BlackOpsMP.exe'),
 202970:('bo2','t6','t6mp.exe'),115300:('mw3','iw5','iw5mp.exe'),
 42680:('mw3','iw5','iw5mp.exe'),
}

# Single-player program that must sit beside the multiplayer one for the Solo/Multijoueur shortcut.
# Only bases whose client CB brings itself and that were launched on a console: CoD2x, CoD4X 21.8, IW4x r5318.
# Modern Warfare 3 and Black Ops II are left out on purpose: CB opens a second Plutonium there, with its
# own sign-in, duplicating the Plutonium launcher.
SOLO={2630:'CoD2SP_s.exe',7940:'iw3sp.exe',10180:'iw4sp.exe'}

# Black Ops 4, not on Steam: known by its verified identity. CB starts it through its own client
# « Launch Project BO4.exe », modes « off » / « on » (game_config.cpp, bo4), no Solo program.
BASES['pc:igdb:83727']=('bo4','bo4','BlackOps4.exe')
ONLINE_ONLY={'pc:igdb:83727'}
CONFIGURABLE=set(SOLO)|ONLINE_ONLY
MODES={'bo4':(('offline','Hors ligne','off'),('online','En ligne','on'))}
DEFAULT_MODES=(('solo','Solo','sp'),('multiplayer','Multijoueur','mp'))


def modes(code):return MODES.get(code,DEFAULT_MODES)  # ((mode id, label, CB mode code), …) by CB game code


def base_key(entry):
    """The key of `BASES` for a catalogue entry: its Steam store AppID, else its verified identity; None otherwise."""
    if not isinstance(entry,dict) or entry.get('identity_unreliable'):return None
    appid=entry.get('store_appid')
    if type(appid) is int and appid in BASES:return appid
    identity=str(entry.get('identity') or '')
    identity=identity[len('explicit:'):] if identity.startswith('explicit:') else identity
    return identity if identity in BASES and type(appid) is not int else None


def plan(game,entry):
    if not isinstance(game,dict) or not isinstance(entry,dict) or not game.get('id') or entry.get('installed_game_id')!=game['id']:
        raise ValueError(tr('Association du Catalogue du jeu non vérifiée', 'Catalog association of the game not verified'))
    appid=base_key(entry)
    if appid is None:
        raise ValueError(tr('Jeu non reconnu par ce profil CB', 'Game not recognised by this CB profile'))
    if game.get('runner') not in ('wine','proton','umu'):raise ValueError(tr('Runtime Windows du jeu à identifier avant configuration CB', 'The game’s Windows runtime must be identified before the CB setup'))
    raw=game.get('install_dir');root=Path(raw) if isinstance(raw,str) and raw else None
    if root is None or not root.is_absolute() or root.is_symlink() or not root.is_dir():raise ValueError(tr('Dossier du jeu indisponible', 'Game folder unavailable'))
    code,key,marker=BASES[appid]
    # A source may keep the game one folder down (« <release>/Call of Duty - Modern Warfare 2/… », measured on a
    # console): the folder of the game's registered program is looked at after the
    # installation folder, as for Plutonium.
    from .community_plutonium_recipe import _game_folders
    relative=None
    for base in _game_folders(root,game.get('executable')):
        # Names on Linux are case-sensitive, but Windows payload casing varies by source.
        children={}
        for child in base.iterdir():
            lowered=child.name.casefold()
            if lowered==marker.casefold():
                if lowered in children:raise ValueError(tr('Fichiers du jeu ambigus', 'Ambiguous game files'))
                children[lowered]=child.name
        relative=children.get(marker.casefold())
        if relative:root=base;break
    if not relative or not regular_inside(root,relative):raise ValueError(tr('Fichiers multijoueur nécessaires absents de cette version', 'Required multiplayer files missing from this version'))
    from .inno_installer import is_windows_pe
    if not is_windows_pe(root/relative):raise ValueError(tr('Exécutable Windows multijoueur invalide dans cette version', 'Invalid multiplayer Windows executable in this version'))
    if any(ord(c)<32 for c in str(root)) or '\\' in str(root):raise ValueError(tr('Chemin Windows du jeu non représentable', 'Windows path of the game cannot be represented'))
    mode=modes(code)[-1][2]  # multiplayer, or online for Black Ops 4: the mode the association is saved with
    return {'game_id':game['id'],'code':code,'property_key':key,'install_root':str(root),
            'windows_root':'Z:'+str(root).replace('/','\\'),'mode':mode,
            'arguments':['-portable','-noupdate','-launch',code,'-mode',mode]}


def configuration(previous,selected):
    if not isinstance(previous,dict):raise ValueError(tr('Configuration CB invalide, fichier existant préservé', 'Invalid CB configuration, existing file preserved'))
    expected=next((row for row in BASES.values() if row[0]==selected.get('code') and row[1]==selected.get('property_key')),None)
    if not expected or selected.get('mode')!=modes(expected[0])[-1][2] or not str(selected.get('windows_root') or '').startswith('Z:'):
        raise ValueError(tr('Plan CB non reconnu', 'CB plan not recognised'))
    key=selected['property_key'];result=dict(previous)
    result.update({key+'-install':selected['windows_root'],key+'-is-installed':'true',key+'-is-steam-install':'false',key+'-game-mode':selected['mode'],
                   'launcher-auto-shortcuts':'false','launcher-close-on-launch':'true','launcher-skip-self-update':'true'})
    return result
