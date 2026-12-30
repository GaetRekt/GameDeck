"""Among the methods of a release that are in the same state, the one most likely to download unattended and fast first.

The first method listed is the one a person takes by default. Measured on a console:
Buzzheavier, 5.9 GB in three minutes; MegaDB, about 150 kB/s (122 MB in thirteen minutes); 1fichier, a minute of
wait, then hours imposed between two free downloads; VikingFile and DataNodes hand a file over only after a
verification a person must pass. The order of the source is kept inside each group, and nothing is removed.
"""
import urllib.parse

from ..core.direct_hoster import can_resolve_known_hoster
from ..core.phone_links import files

# Automatic, but throttled or rationed by the hoster — or, for a container of links (PearCrypt, authorised and read since
# ), automatic only when its mirrors are at a hoster GameDeck downloads from.
LIMITED = ('megadb.net', '1fichier.com', 'pearcrypt.lol')
# A verification or a page GameDeck never answers: « QR téléphone ». Containers and source sites measured
# (« action utilisateur requise », « non prêt », advertising overlays) are counted with them.
# mocha.my (authorised): its page asks a Cloudflare Turnstile verification before every download.
PERSON = ('vikingfile.com', 'datanodes.to', 'filecrypt.co', 'filecrypt.cc', 'ankergames.net', 'mocha.my')


def _host(url):
    try:
        return (urllib.parse.urlsplit(url).hostname or '').casefold().removeprefix('www.')
    except ValueError:
        return ''


def hoster_tier(method):
    """0: every file at a hoster GameDeck downloads from by itself; 1: unknown to GameDeck; 2: limited; 3: needs a person."""
    pages = [pages[0] for _name, pages in files(method) if pages]
    if not pages:
        return 1
    hosts = [_host(url) for url in pages]
    if any(host in PERSON for host in hosts):
        return 3
    if any(host in LIMITED for host in hosts):
        return 2
    return 0 if all(can_resolve_known_hoster(url) for url in pages) else 1
