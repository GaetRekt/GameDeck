"""A hoster that refuses for a quota is not an expired link.

Medieval Dynasty, Crime Boss and Railroader stopped on « HTTP 403 » from pixeldrain. An earlier version read it as an expired link and
asked the same link again, which could not help: the body of the answer said
``{"success":false,"value":"transfer_limit_exceeded","message":"You have exceeded the transfer limit for free pixeldrain
users…"}`` (earlier ``max_concurrent_downloads``). The free quota of the address comes back after about a day.

The reason is read from the refusal's body — the built-in engine's ``HTTPError`` carries it; behind aria2, which keeps
it, one ranged request of a single byte asks the hoster again, for pixeldrain only. The job then keeps its files, says
the reason, is not marked as an expired link, and « Reprendre » asks the same entry again later; the next way to
download is still tried by itself when there is one.
"""
import json
import urllib.error
import urllib.parse
import urllib.request

from .i18n import tr

KNOWN = ('transfer_limit_exceeded', 'max_concurrent_downloads')
PROBE_HOSTS = ('pixeldrain.com', 'pixeldrain.net', 'pixeldra.in')
MAX_BODY = 4096

QUOTA = ('Quota gratuit de {host} atteint pour cette connexion (il revient au bout d’environ 24 h) ; les fichiers déjà '
         'reçus sont gardés. « Reprendre » plus tard repart d’où il en était ; une autre source est essayée si elle existe.')
QUOTA_EN = ('{host}’s free quota is used up for this connection (it comes back after about 24 h); the files already '
            'received are kept. « Resume » later goes on from where it was; another source is tried when there is one.')
BUSY = ('{host} refuse un téléchargement de plus en même temps ; les fichiers déjà reçus sont gardés. « Reprendre » quand '
        'un autre téléchargement de cet hébergeur sera fini.')
BUSY_EN = ('{host} refuses one more download at the same time; the files already received are kept. « Resume » once '
           'another download from this host has finished.')


def refusal_from_body(body):
    """The hoster's reason in a refusal's body, '' when there is none we know."""
    if isinstance(body, bytes):
        body = body[:MAX_BODY].decode('utf-8', 'replace')
    try:
        value = json.loads(str(body or '')).get('value')
    except (ValueError, AttributeError):
        return ''
    return value if value in KNOWN else ''


def read_body(exc):
    """At most MAX_BODY bytes of an HTTPError's body, b'' when it cannot be read."""
    try:
        return exc.read(MAX_BODY) or b''
    except Exception:  # noqa: BLE001 — a body that cannot be read only means no reason
        return b''


def _host(url):
    try:
        return (urllib.parse.urlsplit(str(url or '')).hostname or '').lower()
    except ValueError:
        return ''


def probe(url, timeout=8, opener=urllib.request.urlopen):
    """For pixeldrain only: one ranged request of a single byte, to read the reason aria2 did not keep."""
    host = _host(url)
    if not any(host == h or host.endswith('.' + h) for h in PROBE_HOSTS):
        return ''
    request = urllib.request.Request(url, headers={'Range': 'bytes=0-0', 'User-Agent': 'GameDeck/2.2'})
    try:
        with opener(request, timeout=timeout) as answer:
            answer.read(1)
        return ''
    except urllib.error.HTTPError as exc:
        return refusal_from_body(read_body(exc)) if exc.code in (403, 429, 509) else ''
    except Exception:  # noqa: BLE001 — no answer, no reason
        return ''


def patched(patch, refusal, url=''):
    """The failure's fields for a quota or a busy hoster: its reason said, not an expired link."""
    host = _host(url) or 'l’hébergeur'
    fr, en = (QUOTA, QUOTA_EN) if refusal == 'transfer_limit_exceeded' else (BUSY, BUSY_EN)
    return {**patch, 'error': tr(fr, en).format(host=host), 'hoster_refusal': refusal, 'hoster_quota': True,
            'link_expired': False}


__all__ = ['KNOWN', 'patched', 'probe', 'read_body', 'refusal_from_body']
