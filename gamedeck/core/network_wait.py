"""A direct download waits for the network instead of ending on an error.

The box restarts at night: every link failed within a minute (5 + 15 + 45 seconds), and in the morning the download was
an error to start again by hand. A failure without an answer from the server is now followed by one question: does
anything answer on this network? When nothing does, no mirror is at fault. The file stays, no attempt is counted, and
the network is asked again after 30 seconds, then less and less often, every five minutes at most. After 24 hours
awake without network the download ends as before.

Only a connection is opened (Steam, then a public resolver): nothing is asked, nothing is sent.
"""
import asyncio
import socket
import threading
import time

from .i18n import tr

HOSTS = (('api.steampowered.com', 443), ('steamcommunity.com', 443), ('1.1.1.1', 443))
ANSWER_S = 5.0
FIRST_S, LONGEST_S = 30.0, 300.0
GIVE_UP_S = 24 * 3600.0
TICK_S = 1.0
_woken = [0]


def wake():
    """The console woke up, or someone asks: every waiting download looks at the network now."""
    _woken[0] += 1


def _answers(host, port, found):
    try:
        with socket.create_connection((host, port), timeout=ANSWER_S):
            found.set()
    except OSError:
        pass


def reachable():
    """True when one of the hosts accepts a connection within a few seconds."""
    found = threading.Event()
    asked = [threading.Thread(target=_answers, args=(host, port, found), daemon=True, name='gamedeck-network') for host, port in HOSTS]
    for thread in asked:
        thread.start()
    deadline = time.monotonic() + ANSWER_S
    while time.monotonic() < deadline and not found.wait(.1):
        if not any(thread.is_alive() for thread in asked):
            break
    return found.is_set()


async def wait_for_network(stopped, since, clock=time.monotonic):
    """Sleep until the network answers. ``stopped()`` ends the wait at once (cancelled, held, plugin stopping).
    True when it is back, False when stopped, or without network for GIVE_UP_S since ``since``."""
    pause = FIRST_S
    while True:
        until, woken = clock() + pause, _woken[0]
        while clock() < until and woken == _woken[0]:
            if stopped():
                return False
            await asyncio.sleep(TICK_S)
        if stopped():
            return False
        if await asyncio.to_thread(reachable):
            return True
        if clock() - since >= GIVE_UP_S:
            return False
        pause = min(LONGEST_S, pause * 2)


def size_text(count):
    """A size as a person reads it: « 40,2 Go »."""
    value = max(0, int(count or 0)) / 10 ** 6
    if value >= 1000:
        number, unit = f'{value / 1000:.1f}', ('Go', 'GB')
    else:
        number, unit = f'{value:.0f}', ('Mo', 'MB')
    return tr(number.replace('.', ',') + ' ' + unit[0], number + ' ' + unit[1])


def waiting_words(kept):
    """What the line says while it waits."""
    if kept:
        return tr(f'En attente du réseau · {size_text(kept)} gardés', f'Waiting for the network · {size_text(kept)} kept')
    return tr('En attente du réseau', 'Waiting for the network')


__all__ = ['GIVE_UP_S', 'reachable', 'size_text', 'wait_for_network', 'waiting_words', 'wake']
