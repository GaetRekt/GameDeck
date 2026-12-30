"""Small identity/title helpers shared by catalogue merge paths."""
import re

from .catalog_common import normalize_title

_PACK = re.compile(r'(?:plus |and |with )?(?:the )?(?:digital |official |original )?'
                   r'(?:(?:supporter|soundtrack|ost|art ?book|season pass|dlc|bonus|upgrade)'
                   r'|(?:collector s|collectors|digital deluxe|deluxe|premium|definitive|complete|ultimate|gold|game of the year|goty|anniversary)'
                   r'(?= (?:edition|pack|bundle)))(?: (?:pack|edition|bundle|content|dlc))*')


def without_pack(best, keys):
    """On a console: the card of Necesse read « Necesse: Supporter Pack ». One uploader
    names its 22 versions of the game so, 15 others say « Necesse »; all are the same Steam game. Among the titles of one game, a
    title that is another one followed by the name of a pack or of an edition gives way to that other one. Seen in the
    same catalogue after the first version of the rule: « Medieval Dynasty + Digital Supporter Pack Content ».
    """
    for base in sorted(keys, key=len):
        if base and base != best and best.startswith(base + ' ') and _PACK.fullmatch(best[len(base) + 1:]):
            return base
    return best


def select_fresh_title(ident,sources,cid):
    """Choose a stable display title and its normalized sort/match key.

    ``_group_rows`` already embeds the normalized key in ``title:...`` identities;
    reusing it avoids running release-title normalization a second time across
    10k+ item Hydra/GameSourceHub catalogues. Explicit identities can contain title
    variants, so those retain the historical consensus behavior.
    """
    identities=[str(s.get('identity_title') or '').strip() for s in sources if str(s.get('identity_title') or '').strip()]
    grouped_key=str(ident)[6:] if str(ident).startswith('title:') else ''
    if grouped_key:
        if identities:
            title=min(identities,key=lambda x:(len(x.split()),len(x)))
        else:
            titles=[s.get('title','') for s in sources if s.get('title')]
            title=max(titles,key=lambda x:(len(x.split()),len(x))) if titles else cid
        return title,grouped_key
    if identities:
        normalized=[(value,normalize_title(value)) for value in identities]
        counts={}
        for _,key in normalized:
            counts[key]=counts.get(key,0)+1
        best=without_pack(max(counts,key=lambda key:(counts[key],-len(key))),counts)
        choices=[value for value,key in normalized if key==best]
        return min(choices,key=lambda x:(len(x.split()),len(x))),best
    titles=[s.get('title','') for s in sources if s.get('title')]
    title=max(titles,key=lambda x:(len(x.split()),len(x))) if titles else cid
    return title,normalize_title(title)
