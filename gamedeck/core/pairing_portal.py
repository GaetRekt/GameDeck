"""The phone portal: GameDeck's one-time phone page on ConsoleDeck's remote page.

ConsoleDeck's web remote is the one address of the phone. While a pairing or diagnostic page of GameDeck listens, it is
listed there too (phoneportal.py, the same file in ConsoleDeck and MediaDeck): a phone already paired with the console
opens it without scanning GameDeck's QR code. The entry carries the page's port and one-time path, in a file of the
console user's runtime directory (memory only, 0700); ConsoleDeck hands it to a paired phone only, never to a log.
Nothing changes for the page itself: same server, same LAN check, same expiry. A portal that cannot be written changes
nothing either.
"""
from . import phoneportal

ICONS = {'download_captcha': 'shield', 'download_links': 'download', 'diagnostic-share': 'download'}
HINT = {'fr': 'Page à usage unique', 'en': 'One-time page'}


class PairingPortalMixin:
    portal_home = None
    _portal_board = None

    def _portal_open(self, session, port):
        if not self.portal_home:
            return
        try:
            if self._portal_board is None:
                self._portal_board = phoneportal.Board(str(self.portal_home), 'gamedeck', 'GameDeck')
            self._portal_board.set('step', {
                'name': str(session.get('label') or 'GameDeck'), 'hint': HINT,
                'icon': ICONS.get(str(session.get('purpose') or ''), 'keyboard'), 'port': int(port),
                'path': '/' + str(session.get('token') or ''), 'expires': float(session.get('expires_at') or 0), 'waiting': True})
        except Exception:  # noqa: BLE001 — the portal is a convenience: the page works without it
            pass

    def _portal_close(self):
        board = self._portal_board
        if board is not None:
            try:
                board.set('step', None)
            except Exception:  # noqa: BLE001
                pass
