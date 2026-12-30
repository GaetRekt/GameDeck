"""Release-title cleanup, version extraction and runner hints."""
import re
from .release_metadata_shared import _norm_spaces

_VERSION_PATTERNS = (
    re.compile(r"\(\s*v\.?\s*([^)]+?)\s*\)", re.I),
    re.compile(r"\bv\.?\s*(\d[\w.+-]*(?:\s+(?:build|patch)\s+[\w.+-]+)?)", re.I),
    re.compile(r"\bbuild\s+(\d[\w.+-]*)", re.I),
)

_BRACKET = re.compile(r"\s*\[[^\]]+\]\s*")

_YEAR = re.compile(r"\s*\((?:19|20)\d{2}\)\s*")

_VERSION_PAREN = re.compile(r"\s*\(\s*v\.?\s*(?:[^()]|\([^()]*\))*\)\s*", re.I)

_NOISE_PAREN = re.compile(r"\s*\((?:fixed installer|improved|fix(?:ed)?|repack)\)\s*", re.I)

_DLC_SUFFIX = re.compile(
    r"\s*\+\s*(?:(?:\d+|all)\s+)?(?:dlcs?|bonus(?:\s+content)?|achievements?)\b.*$",
    re.I,
)

_INLINE_VERSION_SUFFIX = re.compile(
    r"\s*[-–—:]?\s*\bv(?:ersion)?\.?\s*\d[0-9A-Za-z]*(?:\.[0-9A-Za-z]+)+(?:[-+._][0-9A-Za-z.-]+)?(?:\s+(?:build|patch)\s+[0-9A-Za-z._+-]+)?\s*$",
    re.I,
)

_BUILD_SUFFIX = re.compile(
    r"\s*[-–—:]?\s*\b(?:build|update|patch|hotfix)\s+(?:v\.?\s*)?[0-9A-Za-z][0-9A-Za-z._+-]*\s*$",
    re.I,
)

_BUILD_PAREN = re.compile(
    r"\s*\(\s*(?:build|update|patch|hotfix)\s+(?:v\.?\s*)?[0-9A-Za-z][0-9A-Za-z._+-]*\s*\)\s*",
    re.I,
)

_EDITION_SUFFIX = re.compile(
    r"\s+(?:collector(?:'|’)?s|digital\s+deluxe|deluxe|premium|definitive|complete|ultimate|gold|grand|game of the year|goty|anniversary)\s+edition(?:\s+collection)?$",
    re.I,
)

_ANNIVERSARY_SUFFIX = re.compile(r"(?:\s*[:\-–—]\s*)?\d+(?:st|nd|rd|th)\s+(?:year\s+)?anniversary(?:\s+(?:edition|update))?$", re.I)

_UPDATE_ANNIVERSARY_SUFFIX = re.compile(r"\s*[:\-–—]\s*\d+(?:st|nd|rd|th)\s+(?:year\s+)?anniversary(?:\s+update)?$", re.I)

_TECH_PIPE_MARKERS = re.compile(
    r"\b(?:multi\d*|goldberg|tenoke|rune|codex|plaza|empress|fitgirl|dodi|repack|portable|"
    r"crack(?:ed)?|steamfix|online[- ]?fix|linuxrulez|proton|vkd3d|dxvk|wine|"
    r"build\s*\d|update\s*\d|hotfix\b|v(?:ersion)?\.?\s*\d)\b",
    re.I,
)

_EMBEDDED_DONATION_SUFFIX = re.compile(
    r"(?:support\s+my\s+work\s+if\s+you\s+like\s+it|consider\s+a\s+donation\s+to\s+support\s+my\s+work)\b.*$",
    re.I,
)

_EMBEDDED_MAGNET_SUFFIX = re.compile(r"magnet\s*link\s*:?\s*$", re.I)

_FILE_NUMERIC_VERSION_TAIL = re.compile(r"\s+\d+(?:\s+\d+){2,}$")

_SCENE_GROUPS = (r'GOG|CODEX|SKIDROW|PLAZA|EMPRESS|TENOKE|RUNE|FLT|DODI|ElAmigos|KaOs|FitGirl|RELOADED|HOODLUM|'
                 r'PROPHET|DARKSiDERS|TiNYiSO|SiMPLEX|P2P|RAZOR1911|GOLDBERG|CPY|DOGE|I_KnoW|Chronos|ANOMALY|RAZOR')

_SCENE_GROUP_SUFFIX = re.compile(r'\s*-\s*(?:%s)\s*$' % _SCENE_GROUPS, re.I)

_SCENE_NOISE = re.compile(r'(?i)(?<![\w])(?:REPACK|PROPER|MULTi\d*|x64|x86|DRM[\s-]?Free|Portable)(?![\w])(?=[\s._-]*(?:$|v?\d))')

_TRADEMARKS = re.compile('[\u2122\u00ae\u00a9]')

_SIZE_NOTE = re.compile(r"[\(\[]\s*(?:from\s+)?[\d.,]+\s*[kmgt]i?b\s*[\)\]]", re.I)  # FitGirl "(From 58.9 GB)"
_CANONICAL_TECH_MARKERS = re.compile(
    r"(?:\[(?=[^\]]*(?:linuxrulez|goldberg|tenoke|rune|codex|plaza|empress|fitgirl|dodi|multi\d*|dxvk|vkd3d|wine|proton|fsync|renpy|unity3d|unreal\s+engine|rpgm|activated|gog))|"
    # Bare "Portable"/"Repack" are words of official titles (Persona 3 Portable,
    # Monster Hunter Portable 3rd); only treat them as noise after a separator.
    r"\b(?:linuxrulez|online[- ]?fix|multi\d+|dxvk|vkd3d|fsync)\b|[-_.(]\s*(?:repack|portable)\b)", re.I,
)

def _strip_unbalanced_edge_parens(value):
    """Remove orphan parentheses without touching balanced title punctuation.

    Real Hydra rows contain forms such as ``Game ) + DLC`` and ``Game (v.123``.
    Keeping those punctuation artefacts changes matching/identity for no useful reason.
    """
    s=_norm_spaces(value)
    stack=[];remove=set()
    for i,ch in enumerate(s):
        if ch=='(':stack.append(i)
        elif ch==')':
            if stack:stack.pop()
            else:remove.add(i)
    remove.update(stack)
    if remove:s=''.join(ch for i,ch in enumerate(s) if i not in remove)
    return _norm_spaces(s)

def _normalize_scene_name(value):
    """« Hollow.Voyage.REPACK », « Hollow_Voyage_v1.2.3 », « HOLLOW.VOYAGE.MULTi12 »,
    « Hollow Voyage-GOG » and « Hollow Voyage™ » were five separate catalogue entries
    with raw titles. Scene-style separators become spaces (acronyms such as
    S.T.A.L.K.E.R. and version numbers are kept), a trailing release-group tag and
    purely technical tokens are dropped, trademark signs removed."""
    value = _TRADEMARKS.sub('', value)
    body = value.split('[', 1)[0]
    if ' ' not in body.strip() and re.search(r'[._]', body) and (body.count('.') + body.count('_')) >= 1:
        protected = re.sub(r'(?i)(?<![A-Za-z])(v?\d+(?:\.\d+){1,3})(?![\d])', lambda m: m.group(1).replace('.', '\x00'), value)
        protected = re.sub(r'((?:\b[A-Za-z]\.){2,}[A-Za-z]?\.?)', lambda m: m.group(1).replace('.', '\x01'), protected)
        protected = re.sub(r'[._]+', ' ', protected)
        value = protected.replace('\x00', '.').replace('\x01', '.')
    for _ in range(3):
        newer = _SCENE_GROUP_SUFFIX.sub('', value)
        newer = _SCENE_NOISE.sub(' ', newer)
        newer = re.sub(r'\s{2,}', ' ', newer).strip(' -_.')
        if newer == value:
            break
        value = newer
    return value

def clean_release_title(raw):
    """Best-effort display/search title from a noisy release title."""
    value = _normalize_scene_name(str(raw or ""))
    # Some forum exports concatenate their donation footer directly to a valid title
    # without even inserting whitespace. Strip only these very specific footer forms.
    value = _EMBEDDED_DONATION_SUFFIX.sub("", value)
    value = _EMBEDDED_MAGNET_SUFFIX.sub("", value)
    # Keep legitimate title punctuation but drop an explicitly technical suffix.
    # This fixes visible Steam-library names such as
    # ``Game | MULTI / Goldberg / v1.2`` without damaging titles which happen to
    # contain a pipe for stylistic reasons.
    if '|' in value:
        pieces = value.split('|')
        for i in range(1, len(pieces)):
            tail = ' | '.join(pieces[i:])
            if _TECH_PIPE_MARKERS.search(tail):
                value = '|'.join(pieces[:i]).strip()
                break
    # Hydra/repack-style feeds commonly put all technical tags after the first [..].
    # Everything before it is a much better title candidate; text after it is often notes.
    if "[" in value:
        value = value.split("[", 1)[0]
    value = _BRACKET.sub(" ", value)
    value = _VERSION_PAREN.sub(" ", value)
    value = _YEAR.sub(" ", value)
    value = _NOISE_PAREN.sub(" ", value)
    value = _BUILD_PAREN.sub(" ", value)
    # A colon/dash + "2nd Year Anniversary" in repack feeds is an update label,
    # not a distinct game title (as seen in the library).  Require the
    # separator and do not strip generic "Anniversary Edition" product names.
    value = _UPDATE_ANNIVERSARY_SUFFIX.sub("", value)
    # DLC/bonus suffixes often follow the version, so remove them first and then
    # strip the now-trailing inline version/build marker.  Repeat once because a
    # feed may use e.g. "Game v1.2 Update 3".
    value = _DLC_SUFFIX.sub("", value)
    for _ in range(2):
        newer = _BUILD_SUFFIX.sub("", _INLINE_VERSION_SUFFIX.sub("", value))
        if newer == value:
            break
        value = newer
    # Drop a duplicated second title after version metadata, e.g. "Game 2 ... Game 2".
    value = _norm_spaces(value)
    half = len(value) // 2
    if half > 4:
        left = value[:half].strip()
        right = value[half:].strip()
        if left and right and left.casefold() == right.casefold():
            value = left
    value = _strip_unbalanced_edge_parens(value)
    # Removing an orphan ``(`` can expose a version suffix that was not matchable
    # during the first cleanup pass. Strip it once more, suffix-only.
    for _ in range(2):
        newer = _BUILD_SUFFIX.sub("", _INLINE_VERSION_SUFFIX.sub("", value))
        if newer == value:
            break
        value = newer
    return _strip_unbalanced_edge_parens(value)


def clean_canonical_title(value):
    """Strip release/runtime noise only when an upstream canonical title is visibly technical.

    Official titles are otherwise preserved verbatim, including legitimate brackets.
    """
    raw=" ".join(str(value or "").split())
    # GameSourceHub sends « Borderlands 2 GOTY (Classic » for a release named « … (Classic) »: the Store showed
    # the cut title. A last parenthesis left open on a few words is closed again.
    if re.search(r'\([^()]{1,40}$', raw) and raw.count('(') == raw.count(')') + 1:raw=raw.rstrip(' -–—')+')'
    if not raw or not _CANONICAL_TECH_MARKERS.search(raw):return raw
    cleaned=" ".join(_SIZE_NOTE.sub(" ",clean_release_title(raw)).split())
    return cleaned if len(cleaned)>=2 else raw

def match_title_variant(value):
    """Strip edition/update suffixes only for matching, not for display."""
    value = _norm_spaces(value)
    value = _EDITION_SUFFIX.sub("", value)
    value = _ANNIVERSARY_SUFFIX.sub("", value)
    return _norm_spaces(value)

def extract_version(raw):
    text = str(raw or "")
    # Scene names (« Hades_v1.38_[DODI] », « Dead.Cells.v35.1.MULTi10-ElAmigos »)
    # hid the version behind separators or dragged the group tag into it.
    if ' ' not in text.split('[', 1)[0].strip() and re.search(r'[._]', text):
        text = re.sub(r'_+', ' ', text)
        text = re.sub(r'(?<=[A-Za-z])\.(?=[A-Za-z])', ' ', text)
        text = re.sub(r'(?i)(\d)\.(?=[A-Za-z])', r'\1 ', text)
    for pattern in _VERSION_PATTERNS:
        m = pattern.search(text)
        if m:
            v = _norm_spaces(m.group(1))
            # Avoid swallowing release tags after a malformed version marker.
            v = re.split(r"\s+\[", v, maxsplit=1)[0]
            v = _SCENE_GROUP_SUFFIX.sub("", v)
            v = re.split(r"(?i)[\s._-]+(?=MULTi\d|REPACK|PROPER|x64|x86)", v, maxsplit=1)[0].strip(" -_.")
            return v[:96]
    return ""

def infer_runner(raw, explicit="auto"):
    explicit = str(explicit or "auto").lower()
    if explicit in {"native", "wine", "proton", "umu"}:
        return explicit
    text = str(raw or "").casefold()
    if "linux native" in text or "[native]" in text:
        return "native"
    if "proton" in text:
        return "proton"
    if re.search(r"\bwine\b", text):
        return "wine"
    return "auto"

def _fallback_file_title(value):
    """Clean a magnet filename only when the human title is unusable."""
    s=clean_release_title(value)
    # Forum exports occasionally encode dotted versions as space-separated numeric
    # tails (``one step from eden 1 8 2``). Three+ numeric components are treated as
    # transport version metadata; a single sequel number is deliberately preserved.
    s=_FILE_NUMERIC_VERSION_TAIL.sub('',s)
    return _norm_spaces(s)
