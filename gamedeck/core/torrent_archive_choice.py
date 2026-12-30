"""Prefer a primary payload over a clearly labelled auxiliary repair archive."""
import re
from pathlib import Path
from .archive_signature import archive_format
from .torrent_resource_archives import drop_resource_archives;from .archive_rank import rank_archives
from .i18n import tr

TWIN_NOTE='Exécutable solo retenu par défaut ; le multijoueur du même jeu est également présent'  # read by payload_sanity.twins_only
def prefer_singleplayer_twin(rows):
    """Tie-break only: ``iw4sp.exe`` before its ``iw4mp.exe`` twin (the multiplayer one of a repack exits at once)."""
    programs={(str(Path(r.get('relative') or '').parent),str(r.get('name') or '').casefold()):r for r in rows if r.get('kind')=='windows-executable'}
    for (folder,name),row in programs.items():
        stem=Path(name).stem
        if not stem.endswith('sp') or row.get('recipe_match'):continue
        twin=programs.get((folder,stem[:-2]+'mp'+Path(name).suffix))
        if twin is not None and not twin.get('recipe_match') and twin.get('score')==row.get('score'):
            row['score']+=1
            row['selection_note']=TWIN_NOTE


def prefer_primary_archives(rows):
    drop_resource_archives(rows);rank_archives(rows)
    prefer_singleplayer_twin(rows)
    archives=[row for row in rows if row.get('kind')=='archive']
    auxiliary=lambda row:bool(re.search(r'(?:^|[._ -])repair(?:$|[._ -])',Path(row.get('name') or '').stem,re.I))
    primary=[row for row in archives if not auxiliary(row)]
    if not primary:return
    for row in archives:
        if auxiliary(row) and not row.get('recipe_match'):
            row['score']-=20
            row['selection_note']=tr('Archive de réparation auxiliaire ; archive principale également présente', 'Auxiliary repair archive; the main archive is present as well')


def classify_opaque_payload(path):
    # Secondary split volumes must not become a second independent install choice.
    if re.search(r'\.(?:r|z)\d{2,3}$', Path(path).name, re.I):
        return None
    return ('archive', 'native', 20) if archive_format(path) else None
