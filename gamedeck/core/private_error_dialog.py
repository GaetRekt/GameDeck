"""An error window of a repack installer, on GameDeck's private display, ends the installation at once.

SplitDeck report, Black Ops II · FitGirl: the unpacker stopped at 77.3 % on a window
titled « ISDone.dll » — « An error occurred while decompressing: Archive header is corrupt! Unarc.dll returned an error
code: -14 ». The window was on the private X server, which nobody sees; the installation stayed « installing » for
85 minutes. Every private installation is now watched for such a window (read-only: titles of the server's own
top-level windows, every two seconds). When one appears, the installer is stopped and the failure says why.
"""
import time

from .inno_private_gate import PrivateGate

TITLES = frozenset({'ISDone.dll'})       # ISDone/Unarc, the unpacker of FitGirl and DODI repacks
LINE = 'GameDeck : fenêtre d’erreur « {title} » de l’installeur — archive corrompue ou incomplète, installation arrêtée'
EXIT = 86
PERIOD = 2.0


class ErrorWatch(PrivateGate):
    """The private server's windows, read for a known error title. Sends nothing to the server."""

    def __init__(self, display, cookie, server, clock=time.monotonic):
        super().__init__(display, cookie, '', server)
        self.clock, self.next_look = clock, 0.0

    def error(self):
        """The title of a known error window now shown, else ''."""
        now = self.clock()
        if now < self.next_look:
            return ''
        self.next_look = now + PERIOD
        return next((row['name'] for row in self._windows() if row.get('name') in TITLES and row.get('mapped')), '')
