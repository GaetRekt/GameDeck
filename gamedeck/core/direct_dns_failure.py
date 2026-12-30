"""A mirror whose name the network's DNS does not resolve is said as such.

The house DNS (a filtering one) and Quad9 did not resolve ``uploads.online-fix.me``; Cloudflare
and Google did. Two direct jobs stopped on « tous les miroirs ont échoué: <urlopen error [Errno -2] Name or service not
known> », and « Réessayer » started again into the same error. With 1.1.1.1 as DNS, both went on.

When every mirror of a volume failed that way, the job says that the network's DNS does not resolve the host (only its
name: never the link), that a DNS filter may block it and that another DNS can be tried. The hosts are kept on the job;
« Réessayer » first asks the DNS again and does not start the same attempt while the name is still unresolved.
"""
import re
import socket
import threading
import urllib.parse
from .i18n import tr

EAI = (-2, -3, -5)   # glibc EAI_NONAME, EAI_AGAIN, EAI_NODATA
_SAID = ('name or service not known', 'temporary failure in name resolution', 'nodename nor servname',
         'no address associated with hostname', 'could not resolve host', 'getaddrinfo failed', 'aria2c exited 19')
_ERRNO = re.compile(r'\[errno (-[235])\]')
_HOST = re.compile(r'(?i)^(?=.{1,253}$)[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$')
HOSTS = 'direct_dns_hosts'
LOOKUP = socket.getaddrinfo
WAIT = 4.0


def unresolved(exc):
    """True when the exception (or the reason/cause it carries) is a failed name resolution."""
    stack, seen = [exc], set()
    while stack and len(seen) < 12:
        item = stack.pop()
        if item is None or id(item) in seen:
            continue
        seen.add(id(item))
        if isinstance(item, socket.gaierror):
            return True
        text = str(item).casefold()
        if any(said in text for said in _SAID) or _ERRNO.search(text):
            return True
        if isinstance(item, BaseException):
            stack.extend((getattr(item, 'reason', None), item.__cause__, item.__context__))
    return False


def host_of(url):
    """The host name of a link, '' when there is none that can be named."""
    try:
        host = urllib.parse.urlsplit(str(url or '')).hostname or ''
    except ValueError:
        return ''
    return host if _HOST.match(host) else ''


def unresolved_host(exc, url):
    """The host of ``url`` when ``exc`` is a failed resolution of it, else ''."""
    return host_of(url) if unresolved(exc) else ''


def _named(hosts):
    return ', '.join(list(dict.fromkeys(hosts))[:3])


def mirrors_failed(idx, total, last_error, hosts):
    """The error of a volume no mirror delivered. ``hosts`` holds, for each mirror tried, its unresolved host or ''."""
    from .download_diagnostics import sanitize_download_text
    if not hosts or not all(hosts):
        return RuntimeError(tr(f'volume {idx+1}/{total}: tous les miroirs ont échoué: {sanitize_download_text(last_error,900)}', f'volume {idx+1}/{total}: every mirror failed: {sanitize_download_text(last_error,900)}'))
    error = RuntimeError(tr(f'volume {idx+1}/{total}: tous les miroirs ont échoué : le DNS de ce réseau ne résout pas '
                         f'{_named(hosts)} (un filtre DNS bloque peut-être ce domaine). Essayer un autre DNS, par exemple '
                         f'1.1.1.1, puis relancer le téléchargement.', f'volume {idx+1}/{total}: every mirror failed: the DNS of this network does not resolve {_named(hosts)} (a DNS filter may block this domain). Try another DNS, for instance 1.1.1.1, then start the download again.'))
    error.unresolved_hosts = tuple(dict.fromkeys(hosts))
    return error


def failure_fields(exc):
    """What the job keeps of such a failure: its hosts, for the next « Réessayer »."""
    hosts = [h for h in getattr(exc, 'unresolved_hosts', None) or () if isinstance(h, str) and _HOST.match(h)]
    return {HOSTS: hosts[:8], 'failure_kind': 'dns'} if hosts else {}


def resolves(host, wait=WAIT):
    """False only when the DNS answers that the name does not resolve; an answer that does not come in time is no proof."""
    box = {}

    def look():
        try:
            LOOKUP(host, 443, type=socket.SOCK_STREAM)
            box['ok'] = True
        except socket.gaierror:
            box['ok'] = False
        except Exception:
            box['ok'] = True

    worker = threading.Thread(target=look, daemon=True, name='gamedeck-dns-check')
    worker.start()
    worker.join(wait)
    return box.get('ok', True)


def still_unresolved(job):
    """The refusal of a retry while the DNS still does not resolve a host this job failed on, else ''."""
    hosts = [h for h in (job or {}).get(HOSTS) or [] if isinstance(h, str) and _HOST.match(h)][:8] if isinstance(job, dict) else []
    left = [h for h in hosts if not resolves(h)]
    if not left:
        return ''
    return (tr(f'Le DNS de ce réseau ne résout toujours pas {_named(left)} (un filtre DNS bloque peut-être ce domaine). '
            f'Essayer un autre DNS, par exemple 1.1.1.1, puis réessayer.', f'The DNS of this network still does not resolve {_named(left)} (a DNS filter may block this domain). Try another DNS, for instance 1.1.1.1, then try again.'))


__all__ = ['EAI', 'HOSTS', 'failure_fields', 'host_of', 'mirrors_failed', 'resolves', 'still_unresolved', 'unresolved',
           'unresolved_host']
