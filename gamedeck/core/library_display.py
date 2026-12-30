"""The name an installed game is shown under.

Two games of a console, installed under early versions of GameDeck, are kept in the library under the title
of their release: « Mini Metro (56 build 85615) », « Lovers in a Dangerous Spacetime 1.4.5 ». That title is what the
row, its launcher and Steam's shortcut were made with: it is not touched. What is shown leaves out the version the
row itself gives — and only that: a number that is not the row's version stays (« Portal 2 », « Prey (2017) »).
"""
from __future__ import annotations

import re

_YEAR = re.compile(r'(?:19|20)\d\d')


def display_title(title, version='') -> str:
    title = ' '.join(str(title or '').split())
    version = ' '.join(str(version or '').split())
    if not title or not re.search(r'\d', version):
        return title
    # « Name (56 build 85615) »: brackets at the end that carry the row's version — but not a year, which names a game
    brackets = re.match(r'^(.*\S)\s*[(\[]([^()\[\]]*)[)\]]$', title)
    if brackets and version.casefold() in brackets.group(2).casefold() and not _YEAR.fullmatch(brackets.group(2).strip()):
        return brackets.group(1)
    # « Name 1.4.5 », « Name v1.4.5 »: the version at the end, when it is written as a version (a sequel's number is not)
    if re.search(r'\d\.\d', version):
        for tail in (' v' + version, ' ' + version):
            if title.casefold().endswith(tail.casefold()):
                return title[:-len(tail)].rstrip(' -–—:')
    return title


def with_display(row):
    """The row as the interface is given it: a copy that also says the title it is shown under."""
    if not isinstance(row, dict):
        return row
    return {**row, 'display_title': display_title(row.get('title'), row.get('version'))}
