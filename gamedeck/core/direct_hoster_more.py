"""Hosters added, each with its own module: recognition by exact page shape, and dispatch.

Also the two ways a flow deals with a wait its page imposes on every visitor (1fichier: 60 s). Asked from the game
sheet, the flow announces it (`Wait`) instead of holding « Installer » for a minute: the transfer is created at once
and waits itself. Asked by the transfer, the flow waits, and tells how long first (`told`).
"""
import contextlib
import threading
from .i18n import tr

_MODE = threading.local()


class Wait(RuntimeError):
    """The wait a page imposes before its link, announced instead of waited: `retry_after` seconds, the file's name."""

    def __init__(self, hoster, seconds, filename, resume=None):
        super().__init__(tr(f'{hoster} : l’hébergeur impose {int(seconds)} s d’attente avant le téléchargement', f'{hoster}: the host imposes {int(seconds)} s of waiting before the download'))
        # `resume()`: the rest of the same visit (the remainder of the wait, then the page's form), for the transfer
        # to go on with. Measured on a console: a second visit of the page one second after the
        # first, each with its own wait, ended on « aucun lien » ; one visit, continued, is what the page expects.
        self.retry_after, self.filename, self.resume = max(1, int(seconds)), filename, resume


@contextlib.contextmanager
def announced():
    """Inside (this thread only): a flow that knows the file and its wait raises `Wait` instead of waiting."""
    _MODE.announce = True
    try:
        yield
    finally:
        _MODE.announce = False


@contextlib.contextmanager
def told(listener):
    """Inside (this thread only): `listener(seconds)` is called before a flow starts a wait its page imposes."""
    _MODE.listener = listener
    try:
        yield
    finally:
        _MODE.listener = None


def announces():
    """True when the caller asked flows to announce a wait instead of spending it."""
    return bool(getattr(_MODE, 'announce', False))


def imposed_wait(hoster, seconds, filename='', resume=None):
    """Called by a flow before the wait of its page: announces it (raises) or reports it, as the caller asked."""
    if getattr(_MODE, 'announce', False) and filename:
        raise Wait(hoster, seconds, filename, resume)
    report_wait(seconds)


def report_wait(seconds):
    """Tell the transfer that asked how long the page makes it wait; nothing else."""
    listener = getattr(_MODE, 'listener', None)
    if listener:
        try:
            listener(int(seconds))
        except Exception:
            pass  # Showing the wait never decides the download.


@contextlib.contextmanager
def wanting(filename='', version=''):
    """Inside (this thread only): the file the method means, for a page that lists several (a Mail Cloud folder)."""
    before = getattr(_MODE, 'wanted', None)
    _MODE.wanted = {'filename': str(filename or ''), 'version': str(version or '')}
    try:
        yield
    finally:
        _MODE.wanted = before


def wanted():
    return dict(getattr(_MODE, 'wanted', None) or {'filename': '', 'version': ''})


def more_name(host, url):
    """Name of the hoster when the address is one of its file pages, else ''."""
    if host == '1fichier.com':
        from .direct_hoster_1fichier import file_id
        return '1fichier' if file_id(url) else ''
    if host in ('buzzheavier.com', 'bzzhr.to', 'bzzhr.co'):
        from .direct_hoster_buzz import page_id
        return 'Buzzheavier' if page_id(url) else ''
    if host == 'megadb.net':
        from .direct_hoster_megadb import page_id as megadb_id
        return 'MegaDB' if megadb_id(url) else ''
    if host in ('fileditchfiles.me', 'fileditchfiles.st', 'itsfileditchfiles.st'):
        from .direct_hoster_fileditch import page_of
        return 'FileDitch' if page_of(url) else ''
    if host in ('appnetica.com', 'cloud.mail.ru'):
        from .direct_hoster_mailcloud import page_kind
        return {'appnetica': 'Appnetica', 'cloud': 'Mail Cloud'}.get(page_kind(url), '')
    if host == 'pearcrypt.lol':
        from .direct_hoster_pearcrypt import container_id
        return 'PearCrypt' if container_id(url) else ''
    return ''


def resolve_more(name, url, origin=''):
    """Parts for one of these hosters, or None for another name. `origin`: the source of the release (MegaDB needs it)."""
    if name == '1fichier':
        from .direct_hoster_1fichier import resolve_1fichier
        return resolve_1fichier(url)
    if name == 'Buzzheavier':
        from .direct_hoster_buzz import resolve_buzzheavier
        return resolve_buzzheavier(url)
    if name == 'MegaDB':
        from .direct_hoster_megadb import resolve_megadb
        return resolve_megadb(url, origin)
    if name == 'FileDitch':
        from .direct_hoster_fileditch import resolve_fileditch
        return resolve_fileditch(url)
    if name in ('Appnetica', 'Mail Cloud'):
        from .direct_hoster_mailcloud import resolve_mailcloud
        return resolve_mailcloud(url, **wanted())
    if name == 'PearCrypt':
        from .direct_hoster_pearcrypt import resolve_pearcrypt
        return resolve_pearcrypt(url, origin)
    return None
