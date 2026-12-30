"""Latin words written with a Cyrillic or Greek twin of a letter.

A shortcut of a console is named « Split Fictiоn » — its last « о » is the Cyrillic letter, put there by the
installer that made it. Reduced to ASCII, the title became « split ficti n »: the Catalogue never knew the game, the
page of its shortcut offered nothing, a search for « Split Fiction » did not find it.

Inside a word that holds a Latin letter, a Cyrillic or Greek letter drawn like a Latin one is read as that Latin
letter. A word with no Latin letter is a word of its own script and stays as it is (« Метро », « Ωμέγα »). Nothing is
renamed: this is how a title is compared, and the name a player adopts is written in Latin letters.
"""
import re

_TWINS = str.maketrans({
    # Cyrillic
    'а': 'a', 'е': 'e', 'о': 'o', 'р': 'p', 'с': 'c', 'у': 'y', 'х': 'x', 'і': 'i', 'ј': 'j', 'ѕ': 's', 'ԁ': 'd',
    'һ': 'h', 'ԛ': 'q', 'ԝ': 'w', 'ӏ': 'l',
    'А': 'A', 'В': 'B', 'Е': 'E', 'К': 'K', 'М': 'M', 'Н': 'H', 'О': 'O', 'Р': 'P', 'С': 'C', 'Т': 'T', 'Х': 'X',
    'У': 'Y', 'І': 'I', 'Ј': 'J', 'Ѕ': 'S', 'Ԛ': 'Q', 'Ԝ': 'W',
    # Greek
    'ο': 'o', 'ν': 'v', 'ι': 'i',
    'Α': 'A', 'Β': 'B', 'Ε': 'E', 'Ζ': 'Z', 'Η': 'H', 'Ι': 'I', 'Κ': 'K', 'Μ': 'M', 'Ν': 'N', 'Ο': 'O', 'Ρ': 'P',
    'Τ': 'T', 'Υ': 'Y', 'Χ': 'X',
})
_WORD = re.compile(r'\w+')
_LATIN = re.compile(r'[A-Za-z]')


def _word(match):
    word = match.group(0)
    return word.translate(_TWINS) if _LATIN.search(word) else word


def latin_lookalikes(value):
    """``value`` with each Cyrillic or Greek twin of a Latin letter read as that letter, inside the words that hold a
    Latin letter; the text itself for an ASCII title (most of them: nothing is done)."""
    text = value if isinstance(value, str) else str(value or '')
    return text if text.isascii() else _WORD.sub(_word, text)
