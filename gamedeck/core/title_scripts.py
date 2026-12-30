"""Titles written in letters that ASCII folding drops.

The identity guard compares titles reduced to ASCII letters and digits. A title written in Chinese, Japanese, Korean
or Cyrillic reduces to nothing, or to the digits and the few Latin words it holds. Two consequences, both met on a
console: identical titles were judged different — every release of such a game was refused, « Aucune source
installable » — and two different games sharing a number were judged the same, in the guard and in the grouping of a
synchronisation.

What ASCII folding keeps is still compared as before; this module adds what it drops.
"""
import re
import unicodedata
from functools import lru_cache

from .memory_forget import forgettable
from .title_lookalikes import latin_lookalikes

from .release_metadata_title import clean_release_title, match_title_variant


@forgettable
@lru_cache(maxsize=16384)
def _other(text):
    text = latin_lookalikes(text)   # A Cyrillic twin inside a Latin word is not a letter of another script
    cleaned = match_title_variant(clean_release_title(text))
    if not cleaned.strip(): cleaned = text  # a title beginning with a bracketed word is erased whole by the cleaning
    return ''.join(c for c in unicodedata.normalize('NFKD', cleaned).casefold() if ord(c) > 127 and c.isalnum())


def other_letters(value):
    """The letters and digits of a title that ASCII folding drops, in order, case-folded; '' for a Latin title."""
    return _other(value if isinstance(value, str) else str(value or ''))


@forgettable
@lru_cache(maxsize=16384)
def _foreign(text):
    # Composed (NFKC), not decomposed: a Korean syllable stays one letter, a voiced kana keeps its voicing; width
    # variants still fold. A Latin letter, accented or not, is Latin by its name.
    return ''.join(c for c in unicodedata.normalize('NFKC', latin_lookalikes(text)).casefold()
                   if ord(c) > 127 and c.isalnum() and not unicodedata.name(c, '').startswith('LATIN'))


def foreign_letters(value):
    """The letters and digits of a title that belong to another script than Latin (Chinese, Japanese, Korean,
    Cyrillic, Greek…), in order, case-folded; '' when it has none. Unlike `other_letters`, a Latin letter that ASCII
    folding drops (ß, ø) is not one of them: this is what a search compares, as written, with no cleaning."""
    return _foreign(value if isinstance(value, str) else str(value or ''))


def foreign_key(title, latin):
    """The key of a title that has no Latin word once reduced to ``latin``, its ASCII form: the digits it keeps,
    then the letters of its own script. '' for a title with a Latin word, or with no letter of another script —
    its Latin form is its key. A title reduced to ASCII became nothing, or its digits alone: « 勇者斗恶龙 2 » and
    « 最终幻想 2 » were both « 2 »."""
    latin = str(latin or '')
    if any(not token.isdigit() for token in latin.split()):return ''
    foreign = foreign_letters(title)
    return f'{latin} {foreign}'.strip() if foreign else ''


_WORDS = re.compile(r'\w+')


@forgettable
@lru_cache(maxsize=32768)
def _sorted_under(text):
    plain = ''.join(c for c in unicodedata.normalize('NFKD', text).casefold() if not unicodedata.combining(c))
    return ' '.join(_WORDS.findall(plain))


def sort_key(title):
    """Where a title stands in the catalogue: as it is read — case and accents aside, punctuation skipped.

    The catalogue was ordered by the form titles are *matched* under. That form reads a Roman numeral as a number
    and keeps ASCII only: « X-COM » stood at « 10 com » among the numbers, « V Rising » at « 5 rising », and the
    titles with no Latin letter all stood first, at nothing, in no order (the Store opened on
    fifteen of them). Digits come first, then Latin letters, then the other scripts, each in its own order."""
    return _sorted_under(title if isinstance(title, str) else str(title or ''))


def title_key(normalized, value):
    """An identity key from a title: its ASCII form, completed by what that form drops. Unchanged for a Latin title."""
    other = other_letters(value)
    return f'{normalized}~{other}' if other else normalized
