"""Audited local community-client profiles; remote metadata cannot add recipes."""
import hashlib
import json
from pathlib import Path

from .community_profiles_text import shown  # noqa: F401  (re-exported: the listing shows the profiles through it)
from .community_standalone_recipes import STANDALONE_PROFILES

PROFILES = (
    {'id': 'northstar', 'name': 'Northstar', 'game': 'Titanfall 2',
     'store_appids': (1237970,), 'markers': ('Titanfall2.exe',),
     'client_files': ('NorthstarLauncher.exe', 'R2Northstar/Northstar.dll'),
     'configurable': True, 'linux': 'Proton / Wine documenté',
     'requirements': 'Titanfall 2 installé et activé, déjà lancé une fois. Le client Northstar doit être présent dans ce dossier.',
     'documentation': 'https://docs.northstar.tf/Wiki/steamdeck-and-linux/installing-on-steamdeck-and-linux/'},
    {'id': 'plutonium', 'name': 'Plutonium', 'game': 'Call of Duty', 'configurable': True,
     'linux': 'Proton', 'requirements': 'World at War, Black Ops, Black Ops II ou Modern Warfare 3 installé avec GameDeck. Compte Plutonium gratuit pour jouer en ligne ; « Play offline » (solo, LAN) sans compte. Client officiel préparé dans un espace privé ; connexion à faire une fois depuis le raccourci Steam pour le jeu en ligne.',
     'documentation': 'https://plutonium.pw/'},
    {'id': 'cb-launcher', 'name': 'CB Launcher', 'game': 'Call of Duty', 'configurable': True,
     'linux': 'Proton documenté', 'requirements': 'Association automatique pour Call of Duty 2, Call of Duty 4 et Modern Warfare 2 (Solo, Multijoueur), et Black Ops 4 (Hors ligne, En ligne). Client officiel séparé du jeu, compte selon le mode.',
     'documentation': 'https://docs.cbservers.xyz/launcher/linux'},
    {'id': 'venice-unleashed', 'name': 'Venice Unleashed', 'game': 'Battlefield 3', 'configurable': False,
     'linux': 'Compatibilité à vérifier', 'requirements': 'Battlefield 3 activé et déjà lancé ; profil GameDeck non disponible.',
     'documentation': 'https://veniceunleashed.net/'},
    {'id': 'warsaw', 'name': 'Warsaw Revamped', 'game': 'Jeu de base à vérifier', 'configurable': False,
     'linux': 'Compatibilité à vérifier', 'requirements': 'Distribution, prérequis et profil GameDeck à vérifier.',
     'documentation': 'https://warsaw.gg/'},
    {'id': 'eldewrito', 'name': 'ElDewrito', 'game': 'Halo Online', 'configurable': False,
     'linux': 'Compatibilité à vérifier', 'requirements': 'Jeu de base, distribution et profil GameDeck à vérifier.',
     'documentation': 'https://eldewrito.fr/guide/'},
) + STANDALONE_PROFILES   # clients without a base game (community_standalone_recipes)

def profile_by_id(launcher_id):
    return next((dict(p) for p in PROFILES if p['id'] == launcher_id), None)

def pair_id(launcher_id, game_id):
    raw=json.dumps([launcher_id,game_id],ensure_ascii=False,separators=(',', ':')).encode('utf-8','backslashreplace')
    return 'community-' + hashlib.sha256(raw).hexdigest()[:24]

def binding_stamp(game):
    # Renames are presentation; changes of payload, source, runtime or location must be rechecked.
    fields=('id','catalog_id','catalog_provider','catalog_source_id','install_dir','executable','version','runner','prefix','compat_tool')
    raw=json.dumps({k:game.get(k) for k in fields},sort_keys=True,ensure_ascii=False,separators=(',', ':')).encode('utf-8','backslashreplace')
    return hashlib.sha256(raw).hexdigest()

def regular_inside(root, relative):
    """Reject symlinks in every client/base marker component, not just the leaf."""
    path=root / relative
    for part in (path, *path.parents):
        if part == root.parent: break
        if part.is_symlink(): return False
    return path.is_file() and path.resolve().is_relative_to(root.resolve())

LEGACY_DEVICES = 4096   # numbers the kernel gives to mounts that have no device of their own (btrfs subvolumes, overlays)

def _client_rows(root, profile):
    rows=[]
    for relative in profile['client_files']:
        if not regular_inside(root,relative): return None
        s=(root/relative).stat();rows.append((relative,s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns))
    return rows

def client_identity(root, profile):
    # Cheap generation check, not a claim that a pre-existing client has a verified release hash.
    # No device number in it: btrfs gives a subvolume another one at each mount, and the files are the same.
    rows=_client_rows(root,profile)
    return '' if rows is None else hashlib.sha256(repr([(row[0],*row[2:]) for row in rows]).encode()).hexdigest()

def same_client(saved, root, profile):
    """Whether the client files are those an association was saved with.

    Formerly the identity hashed the device number too: such an association is still recognised — under the
    number the files have now, or any of those a mount without a device of its own can have had.
    """
    rows=_client_rows(root,profile)
    if rows is None: return False
    if saved==client_identity(root,profile): return True
    former=lambda device: hashlib.sha256(repr([(row[0],device,*row[2:]) for row in rows]).encode()).hexdigest()
    return bool(rows) and any(saved==former(device) for device in (rows[0][1],*range(LEGACY_DEVICES)))
