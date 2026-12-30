"""Whether a game of the Catalogue is adult content — what the console's merged store « Découvrir »
leaves out by default (NovaHome's setting shows it).

Said by the data only, never guessed from a genre such as « Violent » or an age rating (GTA is rated 18 and is no adult
content): IGDB's theme « Erotic », Steam's genres « Sexual Content » / « Nudity » (its content descriptors 3 and 4 when a
row carries them), a source's tag of the same meaning, or an evident word of the title (« Hentai », « Porn », « XXX »,
« NSFW », « Brothel », « Erotic »…). A whole word only: « The Sexy Brutale » or « Essex » are no adult content.

The data first, the title last. The Catalogue's rows carry neither Steam's descriptors nor IGDB's
themes (68 rows of 34 500 had themes): 56 of the 58 games marked were marked by a word of their title. What Steam's store says
of the row's app (descriptors 3 and 4) and IGDB of its identity (« Erotic »), asked in the background with its kind
(``identity_platforms.adult``), now marks it too.
"""
from __future__ import annotations

import re

# IGDB theme, Steam genre and source tags that mean adult content (case-folded).
ADULT_LABELS = frozenset({
    'erotic', 'erotica', 'sexual content', 'nudity', 'adult only sexual content', 'frequent nudity or sexual content',
    'adult', 'adults only', 'adult only', 'adult content', 'nsfw', 'hentai', 'porn', 'pornographic', 'eroge',
})
# Steam's content descriptors: 3 « Adult Only Sexual Content », 4 « Frequent Nudity or Sexual Content ».
ADULT_DESCRIPTORS = frozenset({3, 4})
# Evident words of a title, whole words only.
ADULT_WORDS = re.compile(r'(?<![\w])(?:hentai|porn\w*|xxx|nsfw|brothel|erotic\w*|eroge|lewd|sex|nude|nudity|uncensored'
                         r'|ecchi|r-?18|strip\s+poker)(?![\w])', re.I)

_FIELDS = ('themes', 'genres', 'tags', 'genre')


def _labels(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)):
        out = []
        for item in value[:64]:
            if isinstance(item, str):
                out.append(item)
            elif isinstance(item, dict):
                name = item.get('name') or item.get('description') or item.get('label')
                if isinstance(name, str):
                    out.append(name)
        return out
    return []


def _descriptors(value):
    ids = value.get('ids') if isinstance(value, dict) else value
    out = set()
    for item in ids if isinstance(ids, (list, tuple)) else []:
        try:
            out.add(int(item))
        except (TypeError, ValueError, OverflowError):
            continue
    return out


def _holders(row):
    yield row
    for key in ('enrichment', 'metadata', '_gsh_rich'):
        value = row.get(key)
        if isinstance(value, dict):
            yield value
    sources = row.get('sources')
    for source in sources[:32] if isinstance(sources, list) else []:
        if isinstance(source, dict):
            yield source


def adult_title(title) -> bool:
    """Whether a title says it by an evident word (a whole word)."""
    return bool(ADULT_WORDS.search(str(title or '')))


def adult_content(row) -> bool:
    """Whether a catalogue row (a game, a search answer, a card of the online catalogue) is adult content by its data."""
    if not isinstance(row, dict):
        return False
    if row.get('adult') is True:
        return True
    for holder in _holders(row):
        for field in _FIELDS:
            if any(label.strip().casefold() in ADULT_LABELS for label in _labels(holder.get(field))):
                return True
        if _descriptors(holder.get('content_descriptors')) & ADULT_DESCRIPTORS:
            return True
    from .identity_platforms import adult
    if adult(row):
        return True
    return any(adult_title(row.get(key)) for key in ('title', 'display_title', 'canonical_title'))


__all__ = ['ADULT_DESCRIPTORS', 'ADULT_LABELS', 'ADULT_WORDS', 'adult_content', 'adult_title']
