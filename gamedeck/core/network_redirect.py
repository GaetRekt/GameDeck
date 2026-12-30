"""Redirect trust-zone checks for privileged HTTPS transports.

Private/self-hosted HTTPS endpoints are valid GameDeck sources.  The unsafe case is
when a source that resolves only to public addresses changes trust zone through a
redirect and sends the privileged fetcher to loopback/LAN/link-local/reserved space.
"""
from __future__ import annotations

import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request
from .i18n import tr


def _addresses(host, resolver=None):
    resolver=resolver or socket.getaddrinfo
    host=str(host or '').strip().strip('[]')
    if not host:return []
    try:return [ipaddress.ip_address(host)]
    except ValueError:pass
    out=[]
    try:
        for row in resolver(host,None,0,socket.SOCK_STREAM):
            try:ip=ipaddress.ip_address(row[4][0].split('%',1)[0])
            except (ValueError,IndexError,TypeError):continue
            if ip not in out:out.append(ip)
    except OSError:pass
    return out


def _zone(url, *, resolver=None, remote_ip=''):
    try:host=urllib.parse.urlsplit(str(url or '')).hostname or ''
    except ValueError:return 'unknown'
    ips=[]
    if remote_ip:
        try:ips=[ipaddress.ip_address(str(remote_ip).split('%',1)[0])]
        except ValueError:pass
    if not ips:ips=_addresses(host,resolver)
    if not ips:return 'unknown'
    public=any(x.is_global for x in ips);local=any(not x.is_global for x in ips)
    if public and local:return 'mixed'
    return 'public' if public else 'local'


def redirect_target_allowed(initial_url, target_url, *, resolver=None, remote_ip=''):
    try:
        target=urllib.parse.urlsplit(str(target_url or ''))
    except ValueError:
        return False,tr('URL de redirection invalide', 'Invalid redirect URL')
    if target.scheme.casefold()!='https':return False,tr('protocole non HTTPS', 'protocol is not HTTPS')
    if not target.hostname:return False,tr('hôte HTTPS manquant', 'HTTPS host missing')
    if target.username is not None or target.password is not None:return False,tr('identifiants intégrés dans la redirection refusés', 'credentials embedded in the redirect refused')
    src=_zone(initial_url,resolver=resolver);dst=_zone(target_url,resolver=resolver,remote_ip=remote_ip)
    if src=='public' and dst in {'local','mixed'}:
        return False,tr('redirection d’une source publique vers une adresse locale/privée refusée', 'redirect from a public source to a local/private address refused')
    return True,''


def ensure_redirect_target(initial_url,target_url,*,resolver=None,remote_ip=''):
    ok,reason=redirect_target_allowed(initial_url,target_url,resolver=resolver,remote_ip=remote_ip)
    if not ok:raise RuntimeError(reason)


def ensure_public_https_target(url, *, resolver=None):
    """Require an untrusted hoster-returned URL to resolve only to public IPs."""
    try:p=urllib.parse.urlsplit(str(url or ''))
    except ValueError:raise RuntimeError(tr('URL de téléchargement invalide', 'Invalid download URL'))
    if p.scheme.casefold()!='https' or not p.hostname:raise RuntimeError(tr('cible HTTPS publique requise', 'a public HTTPS target is needed'))
    if p.username is not None or p.password is not None:raise RuntimeError(tr('identifiants intégrés dans la cible refusés', 'credentials embedded in the target refused'))
    ips=_addresses(p.hostname,resolver)
    if not ips:raise RuntimeError(tr('hôte de téléchargement impossible à résoudre', 'download host cannot be resolved'))
    if any(not ip.is_global for ip in ips):raise RuntimeError(tr('cible locale/privée/réservée refusée', 'local/private/reserved target refused'))
    return str(url)


class HTTPSOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self,initial_url=''):
        super().__init__();self.initial_url=str(initial_url or '');self.last_url=self.initial_url
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        initial=self.initial_url or getattr(req,'full_url','')
        ok,reason=redirect_target_allowed(initial,newurl)
        if not ok:raise urllib.error.HTTPError(newurl,code,reason,headers,fp)
        redirected=super().redirect_request(req,fp,code,msg,headers,newurl)
        # urllib preserves Cookie/Authorization by default. Never let runtime resolver
        # credentials escape to another host when a CDN/hoster redirects unexpectedly.
        if redirected is not None:
            def authority(value):
                try:
                    parsed=urllib.parse.urlsplit(str(value or ''));return ((parsed.hostname or '').casefold(),parsed.port or 443)
                except ValueError:return ('',0)
            before,after=authority(getattr(req,'full_url','')),authority(newurl)
            if before[0] and after[0] and before!=after:
                for name in list(redirected.headers):
                    if name.casefold() in {'cookie','authorization','proxy-authorization'}:redirected.remove_header(name)
        self.last_url=newurl
        return redirected


def https_opener_factory(initial_url):
    """(build(ctx), last_url()) for a redirect-policed, system-CA verified opener."""
    redirect=HTTPSOnlyRedirect(initial_url)
    def build(context):
        redirect.last_url=redirect.initial_url
        return urllib.request.build_opener(redirect,urllib.request.HTTPSHandler(context=context))
    return build,(lambda:redirect.last_url)


def resolve_https_redirects(url, *, timeout=15):
    """Resolve redirects under the same trust-zone policy before external tools.

    aria2/curl-like helpers otherwise implement their own redirect stack and can
    bypass :class:`HTTPSOnlyRedirect`.  Resolve once with urllib, then callers can
    disable redirects in the external downloader.  HEAD is cheap; a tiny ranged
    GET is the compatibility fallback for endpoints that reject HEAD.
    """
    initial=str(url or '')
    if urllib.parse.urlsplit(initial).scheme.casefold()!='https':
        raise RuntimeError(tr('HTTPS requis', 'HTTPS required'))
    # System CA bundle (+ AIA intermediates) instead of Decky Python's default store.
    from .tls_trust import open_verified
    build,last_url=https_opener_factory(initial)
    last_error=None
    for method,headers in (('HEAD',{'User-Agent':'GameDeck/2.2'}),
                           ('GET',{'User-Agent':'GameDeck/2.2','Range':'bytes=0-0','Accept-Encoding':'identity'})):
        req=urllib.request.Request(initial,headers=headers,method=method)
        try:
            with open_verified(build,req,timeout=max(1,float(timeout or 1)),failed_url=last_url) as response:
                final=response.geturl() or initial
                ensure_redirect_target(initial,final)
                return final
        except urllib.error.HTTPError as exc:
            last_error=exc
            if method=='HEAD' and exc.code in {400,403,405,501}:
                continue
            raise
    if last_error:
        raise last_error
    return initial
