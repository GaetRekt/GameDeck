"""What is found in a package and is never the game's program: an archive beside it, Unreal's crash reporter."""
import re
from .repair_extras import FOLDER as REPAIR_FOLDER

_VOLUME=re.compile(r'\.(?:zip|7z|rar|tar|tgz|gz|bz2|xz|zst|iso)(?:\.\d+)?$|\.[rz]\d{2,3}$',re.I)


def never_offered(path):
    """Unreal's crash reporter, and what GameDeck itself keeps beside a game (repair_extras): neither is ever the game."""
    return path.name.casefold()=='crashreportclient.exe' or REPAIR_FOLDER in path.parts


def drop_archives_beside_programs(rows, files):
    """An archive is not a program: beside the game's own it is left out of the list the player chooses from (a repair
    archive, wallpapers, mods). One that weighs more than everything else holds the game, and stays."""
    archives=[row for row in rows if row.get('kind')=='archive' and not row.get('recipe_match')]
    if not archives or not any(row.get('kind') in {'windows-executable','native-executable','portable','script'} and not row.get('doubt') and row.get('installable') is not False and int(row.get('score') or 0)>=60 for row in rows):return
    held={row['path'] for row in archives};packed=rest=0
    for path in files:
        try:size=0 if never_offered(path) else path.stat().st_size
        except OSError:continue
        if str(path) in held or _VOLUME.search(path.name):packed+=size   # the other volumes of a split archive are not listed, and weigh with it
        else:rest+=size
    if packed<=rest:rows[:]=[row for row in rows if row.get('path') not in held]
