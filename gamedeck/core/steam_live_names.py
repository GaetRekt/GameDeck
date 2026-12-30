"""Two names of one game, the catalogue's and Steam's: what is compared of them, and the year they say."""
import re
import unicodedata

# A Greek letter that stands for a word of a name (« NINJA GAIDEN Σ2 » is « Ninja Gaiden Sigma 2 »), never one inside a word
_GREEK = {'α': 'alpha', 'β': 'beta', 'γ': 'gamma', 'δ': 'delta', 'λ': 'lambda', 'π': 'pi', 'σ': 'sigma', 'ς': 'sigma', 'φ': 'phi', 'χ': 'chi', 'ψ': 'psi', 'ω': 'omega'}
_ALONE = re.compile('(?<![^\\W\\d_])[' + ''.join(_GREEK) + '](?![^\\W\\d_])')

# Where Steam sells an older game again, at the end of its name: « NINJA GAIDEN Σ [NINJA GAIDEN: Master Collection] »
_SOLD_IN = re.compile(r'(?<=\S)\s*\[[^\[\]]*\b(?:collection|trilogy|anthology|compilation)\b[^\[\]]*\]\s*$', re.I)
_YEAR = re.compile(r'(?<=\S)\s*\(((?:19|20)\d\d)\)\s*$')


def plain(name):
    """A name as the comparison reads it: no accents, no ® ™ ©, letters and digits in lower case, one space between words."""
    t = unicodedata.normalize('NFKD', re.sub(r'[®™©]', ' ', str(name or '')))   # « ™ » is « TM » once normalised
    t = ''.join(c for c in t if not unicodedata.combining(c)).casefold()
    t = _ALONE.sub(lambda m: f' {_GREEK[m.group()]} ', t)
    return ' '.join(re.findall(r'[^\W_]+', t))


def unmarked(name):
    """A name as another site is asked for it: without its ® ™ ©, which PCGamingWiki and ROMDeck find nothing with."""
    return ' '.join(re.sub(r'[®™©]', '', str(name or '')).split())


def without_year(name):
    """A name without the year it says at its end."""
    return _YEAR.sub('', str(name or ''))


def sold_again(name):
    """Whether Steam's ``name`` says it is an older game sold again within a collection."""
    return bool(_SOLD_IN.search(str(name or '')))


def name_year(name):
    """The year a name says (« Resident Evil 2 (1998) »), 0 without one."""
    found = _YEAR.search(_SOLD_IN.sub('', str(name or '')))
    return int(found.group(1)) if found else 0


def bare(name):
    """The name two games are compared by: ``plain``, without the collection Steam sells it in, its year nor a leading « The »."""
    t = plain(_YEAR.sub('', _SOLD_IN.sub('', str(name or ''))))
    return t[4:] if t.startswith('the ') else t


def one_more(name):
    """Whether a name ends on a « + » (« PAC-MAN MUSEUM+ »): another game than the one named without it."""
    return bool(re.search(r'\+\W*$', _YEAR.sub('', _SOLD_IN.sub('', str(name or '')))))


def with_greek(title):
    """The title with its Greek letter instead of its word, '' without one: Steam's search finds « Ninja Gaiden Σ », nothing
    for « Ninja Gaiden Sigma »."""
    letters = {word: letter.upper() for letter, word in _GREEK.items()}
    out = re.sub(r'[A-Za-z]+', lambda m: letters.get(m.group().lower(), m.group()), str(title or ''))
    return out if out != str(title or '') else ''


def same_game(title, name):
    """Whether Steam's ``name`` is the game the catalogue calls ``title``: the same words, or a name that keeps every number of
    the title and half of its words at least (« The Witcher 3 Wild Hunt GOTY Edition » is « The Witcher 3: Wild Hunt »;
    « Call of Duty: Black Ops 6 » is not « Call of Duty® »)."""
    a, b = plain(title), plain(name)
    if not a or not b:
        return False
    if a == b:
        return True
    tw, nw = a.split(), set(b.split())
    if any(w.isdigit() and w not in nw for w in tw):
        return False
    return sum(1 for w in tw if w in nw) * 2 >= len(tw)
