"""When two titles that look alike are two games (adoption of a shortcut).

An adoption says « this shortcut is that game »: the page of the shortcut then offers to manage it as that game,
with its releases and its updates. Two titles 0.84 alike letter by letter were taken for the same game; the rules
here say when they are not, whatever their score. A search does not use them: what it finds is shown as a
suggestion, and a title one letter away from what was typed is what a search is for.
"""
EDITION = frozenset('edition goty game of the year definitive complete ultimate gold deluxe premium collector collectors s remastered remaster hd enhanced '
                    'anniversary special digital classic redux director directors cut extended royal platinum legendary standard dx plus launcher pc '
                    'multiplayer'.split())


def sequel_apart(a, b):
    """Whether two titles are a game and its sequel: one is the other followed by a number, or they are the same
    words with other numbers (« Portal 2 » / « Portal 3 », two letters apart)."""
    short, long = (a, b) if len(a) < len(b) else (b, a)
    if long.startswith(short + ' ') and long[len(short) + 1:].split(' ', 1)[0].isdigit():return True
    return a != b and [t for t in a.split() if not t.isdigit()] == [t for t in b.split() if not t.isdigit()]


def letters_apart(a, b):
    """Whether two titles as compared are not the same letters in the same order, spaces aside.

    The shortcut « Portal 3 » was offered as « Postal III », 0.875 alike: two games. Among the 15 940 titles of a console, 632 pairs that are not a game and its sequel are 0.84 alike
    or more, and 630 of them are two games — a letter replaced (« A Day Out » / « A Way Out », « Overlord » /
    « Overload », « Bakery Simulator » / « Banker Simulator » at 0.94), added or left out (« Rain World » / « Train
    World » at 0.95, « Portal » / « Sportal », « Inside » / « Insiders », « NBA 2K9 » / « NBA 2K19 »). The two others
    are one title written in one word or in two (« Night Club Simulator » / « NightClub Simulator »), as are
    « Snow Runner » / « SnowRunner » and « Baldurs Gate » / « Baldur's Gate ».
    """
    return a.replace(' ', '') != b.replace(' ', '')


def more_than_an_edition(a, b):
    """Whether what the longer of two titles adds to the shorter — which it begins with — is more than an edition.

    « Dark Souls » is « Dark Souls: Prepare to Die Edition » and « Minecraft Launcher » is « Minecraft »; « Stray »
    is not « Stray Gods: The Roleplaying Musical », nor « Star Trek » « Star Trek: Bridge Commander ». On the test
    console 1 191 pairs of titles begin one with the other, each offered as the other at 0.94 when the catalogue
    lacked the game itself; for more than a thousand of them what is added is a subtitle, a spin-off, a collection.
    What is added is an edition when it is made of the words editions are named with, or is a name of at most
    three words followed by « edition ».
    """
    short, long = sorted((a, b), key=len)
    rest = long[len(short):].split()
    return not (all(word in EDITION for word in rest) or (rest[-1:] == ['edition'] and len(rest) <= 4))
