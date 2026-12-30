"""Redacted diagnostics for direct HTTP transports.

The direct-download path may receive signed URLs and authenticated hoster headers.  Support
logs therefore keep enough information to identify the failing mirror (host + path) while
*always* dropping query strings, fragments and user-info.  This module is intentionally
side-effect free so both aria2 and urllib can use the same failure vocabulary.
"""
from __future__ import annotations

import re
import socket
import ssl
import urllib.error
import urllib.parse

from .i18n import tr
from .redaction import redact_text

# aria2 1.37 EXIT STATUS vocabulary.  Keep the strings user-facing and concise; stderr
# remains available separately when aria2 can explain the exact option/server problem.
ARIA_EXIT_REASONS = {
    1: 'erreur aria2 inconnue',
    2: 'délai réseau dépassé',
    3: 'ressource introuvable',
    4: 'trop de réponses « ressource introuvable »',
    5: 'débit inférieur à la limite minimale',
    6: 'problème réseau',
    7: 'téléchargement inachevé à l’arrêt d’aria2',
    8: 'le serveur ne permet pas la reprise requise',
    9: 'espace disque insuffisant',
    10: 'état .aria2 incompatible (taille de pièce)',
    11: 'le même fichier est déjà téléchargé par aria2',
    12: 'le même torrent est déjà actif',
    13: 'le fichier existe déjà',
    14: 'échec du renommage du fichier',
    15: 'impossible d’ouvrir le fichier existant',
    16: 'impossible de créer/tronquer le fichier',
    17: 'erreur d’entrée/sortie fichier',
    18: 'impossible de créer le dossier',
    19: 'échec de résolution DNS',
    20: 'document Metalink invalide',
    21: 'commande FTP échouée',
    22: 'en-tête HTTP invalide ou inattendu',
    23: 'trop de redirections HTTP',
    24: 'autorisation HTTP refusée',
    25: 'fichier bencode invalide',
    26: 'fichier torrent corrompu ou incomplet',
    27: 'URI Magnet invalide',
    28: 'option aria2 invalide/non reconnue',
    29: 'serveur distant surchargé ou en maintenance',
    30: 'requête JSON-RPC invalide',
    32: 'échec de validation du checksum',
}
ARIA_EXIT_REASONS_EN = {
    1: 'unknown aria2 error', 2: 'network timeout', 3: 'resource not found', 4: 'too many “resource not found” answers',
    5: 'speed below the minimum limit', 6: 'network problem', 7: 'download unfinished when aria2 stopped',
    8: 'the server does not allow the required resume', 9: 'not enough disk space', 10: 'incompatible .aria2 state (piece size)',
    11: 'the same file is already being downloaded by aria2', 12: 'the same torrent is already active', 13: 'the file already exists',
    14: 'renaming the file failed', 15: 'cannot open the existing file', 16: 'cannot create/truncate the file',
    17: 'file input/output error', 18: 'cannot create the folder', 19: 'DNS resolution failed', 20: 'invalid Metalink document',
    21: 'FTP command failed', 22: 'invalid or unexpected HTTP header', 23: 'too many HTTP redirects', 24: 'HTTP authorisation refused',
    25: 'invalid bencode file', 26: 'corrupt or incomplete torrent file', 27: 'invalid Magnet URI', 28: 'invalid/unrecognised aria2 option',
    29: 'remote server overloaded or in maintenance', 30: 'invalid JSON-RPC request', 32: 'checksum validation failed',
}

_ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')
_URL = re.compile(r'https?://[^\s<>"\']+', re.I)


def safe_download_url(value: object, max_path: int = 220) -> str:
    """Return an identifiable URL with every credential-like component removed."""
    raw = str(value or '').strip()
    try:
        p = urllib.parse.urlsplit(raw)
        if p.scheme.casefold() not in {'http', 'https'} or not p.hostname:
            return ''
        host = p.hostname
        if ':' in host and not host.startswith('['):
            host = f'[{host}]'
        if p.port:
            host = f'{host}:{p.port}'
        path = p.path or '/'
        if len(path) > max_path:
            # Keep the filename/end of the path, which is usually what distinguishes mirrors.
            path = '/…' + path[-max(32, max_path - 2):].lstrip('/')
        return urllib.parse.urlunsplit((p.scheme.casefold(), host, path, '', ''))
    except Exception:
        return ''


def sanitize_download_text(value: object, limit: int = 4096) -> str:
    """Redact headers/secrets and strip *all* URL queries from transport output."""
    text = _ANSI.sub('', str(value or '')).replace('\x00', '')
    text = _URL.sub(lambda m: safe_download_url(m.group(0)) or '[URL expurgée]', text)
    text = redact_text(text)
    text = re.sub(r'(?i)\b(authorization|proxy-authorization|cookie|set-cookie)\s*:\s*[^\r\n]+', r'\1: ********', text)
    text = text.strip()
    return text[-max(128, int(limit)):] if len(text) > limit else text


def aria_exit_reason(code: object) -> str:
    try:
        rc = int(code)
    except (TypeError, ValueError):
        return tr('erreur aria2', 'aria2 error')
    if rc in ARIA_EXIT_REASONS:
        return tr(ARIA_EXIT_REASONS[rc], ARIA_EXIT_REASONS_EN[rc])
    return tr(f'erreur aria2 (code {rc})', f'aria2 error (code {rc})')


def _root_reason(exc: BaseException) -> BaseException:
    reason = getattr(exc, 'reason', None)
    return reason if isinstance(reason, BaseException) else exc


def exception_diagnostic(exc: BaseException, url: object = '', stage: str = '') -> dict:
    """Classify an actual network exception without issuing a second probe request."""
    root = _root_reason(exc)
    out = {
        'failure_stage': str(stage or 'http'),
        'failure_kind': 'network',
        'failure_detail': sanitize_download_text(f'{type(root).__name__}: {root}', 900),
        'attempt_url': safe_download_url(url),
    }
    try:
        host = urllib.parse.urlsplit(str(url or '')).hostname or ''
    except Exception:
        host = ''
    if host:
        out['network_host'] = host[:253]

    if isinstance(exc, urllib.error.HTTPError):
        out.update(failure_kind='http', http_status=int(exc.code or 0),
                   failure_detail=sanitize_download_text(f'HTTP {exc.code} {exc.reason}', 900))
        if int(exc.code or 0) in (403, 429, 509):   # A hoster's quota said in the refusal's body (core/hoster_quota)
            from .hoster_quota import read_body, refusal_from_body
            refusal = refusal_from_body(read_body(exc))
            if refusal:
                out['hoster_refusal'] = refusal
        final = safe_download_url(getattr(exc, 'url', '') or url)
        if final:
            out['resolved_url'] = final
    elif isinstance(root, ssl.SSLCertVerificationError) or 'certificate verify failed' in str(root).lower():
        out.update(failure_kind='tls', failure_detail=sanitize_download_text(tr(f'Validation TLS refusée : {root}', f'TLS validation refused: {root}'), 900))
    elif isinstance(root, socket.gaierror):
        out.update(failure_kind='dns', failure_detail=sanitize_download_text(tr(f'Résolution DNS impossible : {root}', f'DNS resolution impossible: {root}'), 900))
    elif isinstance(root, (TimeoutError, socket.timeout)):
        out.update(failure_kind='timeout', failure_detail=sanitize_download_text(tr(f'Délai de connexion/réponse dépassé : {root}', f'Connection/answer timeout: {root}'), 900))
    elif isinstance(root, ConnectionRefusedError):
        out.update(failure_kind='connection-refused', failure_detail=sanitize_download_text(tr(f'Connexion refusée : {root}', f'Connection refused: {root}'), 900))
    elif isinstance(root, ConnectionResetError):
        out.update(failure_kind='connection-reset', failure_detail=sanitize_download_text(tr(f'Connexion réinitialisée : {root}', f'Connection reset: {root}'), 900))
    elif any(words in str(root).lower() for words in ('page web au lieu du fichier', 'web page instead of the file')):
        out.update(failure_kind='unexpected-content', failure_detail=sanitize_download_text(str(root), 900))
    elif 'checksum' in str(root).lower():
        out.update(failure_kind='checksum', failure_detail=sanitize_download_text(str(root), 900))
    elif isinstance(root, OSError):
        eno = getattr(root, 'errno', None)
        if eno is not None:
            out['os_errno'] = int(eno)
        out.update(failure_kind='io-network', failure_detail=sanitize_download_text(tr(f'Erreur réseau/système : {root}', f'Network/system error: {root}'), 900))
    elif isinstance(exc, urllib.error.URLError):
        out.update(failure_kind='url', failure_detail=sanitize_download_text(tr(f'URL inaccessible : {root}', f'URL unreachable: {root}'), 900))
    return {k: v for k, v in out.items() if v not in ('', None)}


def aria_failure_diagnostic(code: object, url: object = '', output: object = '') -> dict:
    try:
        rc = int(code)
    except (TypeError, ValueError):
        rc = -1
    reason = aria_exit_reason(rc)
    kind = {
        2: 'timeout', 3: 'http-not-found', 6: 'network', 9: 'disk', 19: 'dns',
        22: 'http-header', 23: 'redirect', 24: 'http-auth', 28: 'aria-option',
        29: 'server-overload', 32: 'checksum',
    }.get(rc, 'aria2')
    tail = sanitize_download_text(output, 3500)
    out = {
        'transport_engine': 'aria2',
        'aria_exit_code': rc,
        'aria_exit_reason': reason,
        'failure_kind': kind,
        'failure_stage': 'aria2',
        'failure_detail': tail or reason,
        'attempt_url': safe_download_url(url),
    }
    if tail:
        out['aria_output_tail'] = tail
    return {k: v for k, v in out.items() if v not in ('', None)}


def diagnostic_log_line(prefix: str, details: dict) -> str:
    """Compact one-line summary for gamedeck.log; details also live in downloads.json."""
    bits = [str(prefix or 'direct').strip()]
    for key, label in (
        ('transport_engine', 'engine'), ('attempt_url', 'url'), ('resolved_url', 'final'),
        ('http_status', 'http'), ('aria_exit_code', 'aria_rc'), ('aria_exit_reason', 'aria_reason'),
        ('failure_kind', 'kind'), ('failure_stage', 'stage'), ('failure_detail', 'detail'),
    ):
        value = details.get(key)
        if value not in (None, ''):
            bits.append(f'{label}={sanitize_download_text(value, 1000)}')
    return sanitize_download_text(' | '.join(bits), 3500)


__all__ = [
    'ARIA_EXIT_REASONS', 'aria_exit_reason', 'aria_failure_diagnostic',
    'diagnostic_log_line', 'exception_diagnostic', 'safe_download_url',
    'sanitize_download_text',
]
