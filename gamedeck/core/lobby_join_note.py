"""One line for the log about a lobby join that ended.

Until then the outcome was told to the social plugin only. On a console, a first press
started the game without entering the lobby; the social plugin's page was gone and the log held nothing to read.

No lobby, no account: the borrowed AppID, how many times the lobby was handed to Steam, and GameDeck's own sentence
when the join failed.

The count is not bounded to the first nine requests: a game that refuses the lobby is asked again while it
runs: Lethal Company, joined on a console at the tenth request, was written « remis 0 fois ».
Two digits are kept.
"""

MOST = 99


def join_note(borrowed, ok, reason, handed):
    appid = borrowed if type(borrowed) is int and 0 < borrowed < 0x80000000 else 0
    count = handed if type(handed) is int and 0 <= handed <= MOST else 0
    if ok is True:
        return f'salon Steam (identité {appid}) : rejoint, salon remis {count} fois'
    said = ' '.join(''.join(c if c.isprintable() else ' ' for c in reason[:400]).split())[:200] if isinstance(reason, str) else ''
    return f'salon Steam (identité {appid}) : non rejoint, salon remis {count} fois — {said or "sans motif"}'
