"""Safe, bounded GameSourceHub media failure categories for support exports.

The HTTP transport may wrap the underlying TLS or HTTP error in RuntimeError.
Never include exception text in telemetry: upstream errors can embed signed URLs.
"""
from __future__ import annotations

import re
import socket
import ssl
import urllib.error
from .i18n import tr


def classify_media_failure(exc):
    """Return (short category, HTTP status or 0, actionable hint) without PII."""
    seen=set();chain=[];current=exc
    while current is not None and id(current) not in seen and len(chain)<5:
        seen.add(id(current));chain.append(current)
        current=getattr(current,'__cause__',None) or getattr(current,'reason',None)
        if not isinstance(current,BaseException):break
    code=0
    for error in chain:
        value=getattr(error,'code',None)
        if isinstance(value,int) and 400<=value<=599:code=value;break
    for error in chain:
        if isinstance(error,(ssl.SSLError,ssl.CertificateError)):
            return 'tls',code,tr('Certificat ou chaîne TLS du serveur média à vérifier', 'Media server certificate or TLS chain to check')
        if isinstance(error,socket.gaierror):
            return 'dns',code,tr('Résolution DNS du serveur média à vérifier', 'Media server DNS resolution to check')
        if isinstance(error,(TimeoutError,socket.timeout)):
            return 'timeout',code,tr('Connexion média expirée : vérifier serveur et reverse proxy', 'Media connection timed out: check the server and the reverse proxy')
        if isinstance(error,ConnectionRefusedError):
            return 'connection',code,tr('Connexion refusée par le serveur média', 'Connection refused by the media server')
    # A curl fallback can raise RuntimeError instead of HTTPError/SSLError.
    message=' '.join(str(error)[:512] for error in chain).lower()
    if not code:
        match=re.search(r'(?:http(?:\s+error)?|status|returned\s+error|code)\s*[:=]?\s*([45]\d{2})\b',message)
        if match:code=int(match.group(1))
    if code:
        if code in (401,403):return 'access',code,tr('Vérifier l’accès public aux médias (GSH_PUBLIC_MEDIA) et le reverse proxy', 'Check the public access to media (GSH_PUBLIC_MEDIA) and the reverse proxy')
        if code==404:return 'missing',code,tr('Média absent : vérifier les identifiants canoniques et le cache', 'Media missing: check the canonical identifiers and the cache')
        if code==429:return 'rate-limited',code,tr('Service média limité : espacer les nouvelles requêtes', 'Media service rate-limited: space out new requests')
        if code>=500:return 'upstream',code,tr('Service média ou proxy en erreur HTTP 5xx', 'Media service or proxy in HTTP 5xx error')
        return 'http',code,tr('Erreur HTTP du service média', 'HTTP error of the media service')
    if any(s in message for s in ('certificate verify','ssl certificate','certificate problem','tls handshake')):
        return 'tls',0,tr('Certificat ou chaîne TLS du serveur média à vérifier', 'Media server certificate or TLS chain to check')
    if any(s in message for s in ('name or service not known','could not resolve host','temporary failure in name resolution')):
        return 'dns',0,tr('Résolution DNS du serveur média à vérifier', 'Media server DNS resolution to check')
    if 'timed out' in message or 'timeout' in message or 'curl: (28)' in message:
        return 'timeout',0,tr('Connexion média expirée : vérifier serveur et reverse proxy', 'Media connection timed out: check the server and the reverse proxy')
    if any(s in message for s in ('json invalide','invalid json','jsondecodeerror','expecting value','mais illisible','but unreadable','catalogue illisible','unreadable catalogue')):
        return 'invalid-json',0,tr('Le serveur n’a pas renvoyé de données lisibles : vérifier l’adresse et la connexion', 'The server sent nothing readable: check the address and the connection')
    if any(s in message for s in ('connection refused','couldn\'t connect','failed to connect')):
        return 'connection',0,tr('Connexion refusée par le serveur média', 'Connection refused by the media server')
    return 'other',0,tr('Images du catalogue en ligne inaccessibles : vérifier son adresse dans les Paramètres', 'The online catalog’s pictures are unreachable: check its address in the Settings')
