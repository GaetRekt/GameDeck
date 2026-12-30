"""Stable game identity and matching normalization for release metadata."""
import re
import unicodedata
from .release_metadata_shared import _GENERIC_FILE_TITLES, _norm_spaces

_ROMAN_SEQUEL = {
    'ii': '2', 'iii': '3', 'iv': '4', 'v': '5', 'vi': '6', 'vii': '7', 'viii': '8', 'ix': '9', 'x': '10',
    'xi': '11', 'xii': '12', 'xiii': '13', 'xiv': '14', 'xv': '15', 'xvi': '16', 'xvii': '17',
    'xviii': '18', 'xix': '19', 'xx': '20',
}

_NON_TITLE_RELEASE = re.compile(
    r"^(?:"
    r"support\s+my\s+work\b|"
    r"consider\s+a\s+donation\s+to\s+support\s+my\s+work\b|"
    r"contents\s*:|"
    r"before\s+starting\s+the\s+game\b|"
    r"double\s+click\s+on\s+the\s+main\s+interface\b|"
    r"there\s+is\s+a\s+broken\s+file\b|"
    r"[►>\s]*show\s+spoiler\b|"
    r"magnet\s+link\s*:?\s*$|"
    r"(?:btc|eth|harmony\s+one)\s*:|"
    r"these\s*users\s*thanked\s*the\s*author|"
    r"jump\s+to\s+page\s*:?\s*$"
    r")", re.I,
)

_GENERIC_IDENTITY_FILES = _GENERIC_FILE_TITLES | {"launcher", "start", "run"}

_PLACEHOLDER_TITLE = re.compile(r"^(?:jeu\s+inconnu|unknown|untitled)$", re.I)
_CANONICAL_STEAM_ID = re.compile(r'^(?:pc:)?steam:(\d+)$', re.I)


def steam_appid_from_canonical(value):
    """Return an official Steam Store AppID encoded in a canonical identity."""
    m=_CANONICAL_STEAM_ID.fullmatch(str(value or '').strip())
    if not m:return None
    try:appid=int(m.group(1))
    except (TypeError,ValueError):return None
    return appid if 0<appid<0x80000000 else None

def looks_like_non_title(value):
    """True only for strong forum/navigation/donation text known to leak into Hydra titles."""
    return bool(_NON_TITLE_RELEASE.search(_norm_spaces(value)))

def looks_like_placeholder_title(value):
    """True for exact placeholder titles that cannot safely identify a game."""
    return bool(_PLACEHOLDER_TITLE.fullmatch(_norm_spaces(value)))

def identity_title(display, file_title):
    """Conservative Hydra identity anchor.

    A repack feed often renames the *same base game* after its newest DLC
    (``Factorio: Space Age``, ``Stellaris: BioGenesis``...) while keeping the
    magnet filename as the base application.  If the filename is a clean prefix
    of the human title, use it only for catalogue identity. Conversely, versioned
    filenames such as ``caves_of_qud_2_0_...`` keep the human title because the
    human title is their prefix. Unrelated/mislabelled filenames are ignored.
    """
    disp=_norm_spaces(display); fn=_norm_spaces(file_title)
    if not disp or not fn:return disp or fn
    dn=normalize_match_name(disp); fnn=normalize_match_name(fn)
    if not fnn or fnn in _GENERIC_IDENTITY_FILES or len(fnn)<3:return disp
    if dn==fnn:return disp
    # Never collapse sequel numbers just because a sloppy payload filename omits them.
    # Years are ignored by numeric_title_tokens(), so edition/update years do not block
    # a legitimate base-game identity.
    if numeric_title_tokens(disp) != numeric_title_tokens(fn):return disp
    if fnn.startswith(dn+' '):return disp  # filename merely appends version/build data
    if dn.startswith(fnn+' '):return fn    # release title appends DLC/edition/update wording
    # Collection feeds sometimes insert the newest chapter/DLC *inside* a stable
    # bundle title instead of appending it, e.g.:
    #   "12 Labours ... Ghost Sheep - Collector's Edition Collection (Parts I-XVIII)"
    # while dn= stays "12 Labours ... Collector's Edition Collection".  Prefix-only
    # matching misses that and creates a new catalogue game for each update.  Accept a
    # stable collection filename when all of its words occur in order in the human
    # title; sequel-number parity above still protects Game/Game 2 from collapsing.
    dt=dn.split();ft=fnn.split()
    if 'collection' in ft and 'collection' in dt and len(ft)>=4:
        pos=0
        for token in dt:
            if pos < len(ft) and token == ft[pos]:pos += 1
        if pos == len(ft) and len(ft)/max(1,len(dt)) >= .48:
            return fn
    return disp

def normalize_match_name(value):
    # ASCII apostrophe was previously turned into a space while typographic ’ was
    # discarded by ASCII folding.  That made "Pandora's" and "Pandora’s" different
    # token streams and needlessly lowered otherwise exact Steam matches.
    raw = str(value or "").replace("'", "").replace("’", "").replace("‘", "").replace("`", "")
    # '+' is identity-bearing for titles such as N++ and C++. Losing it collapsed N++
    # to the one-letter query "N", producing unrelated Steam/PCGW candidates.
    raw = raw.replace("++", " plusplus ").replace("+", " plus ")
    s = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    s = s.casefold().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    tokens = _norm_spaces(s).split()
    # Matching-only canonicalisation: sequel numerals are frequently mixed as
    # ``II``/``2`` by different manifests.  Deliberately do not rewrite ``I`` as
    # it appears as an ordinary word in many real game names.
    structural={'part','parts','chapter','chapters','volume','vol','book','episode','season'}
    def sequel_token(i,t):
        if t not in _ROMAN_SEQUEL:return t
        # Do not turn collection ranges such as ``Parts I-XVIII`` into sequel
        # numbers.  Hyphens become token separators before this point.
        if i>0 and tokens[i-1] in structural:return t
        if i>1 and tokens[i-2] in structural and tokens[i-1] in {'i',*list(_ROMAN_SEQUEL)}:return t
        return _ROMAN_SEQUEL[t]
    tokens = [sequel_token(i,t) for i,t in enumerate(tokens)]
    return ' '.join(tokens)

def numeric_title_tokens(value):
    # Years are rarely identity-bearing; sequel numbers usually are.
    out = []
    for token in re.findall(r"\b\d+\b", normalize_match_name(value)):
        n = int(token)
        if 1900 <= n <= 2100:
            continue
        out.append(token)
    return tuple(out)
