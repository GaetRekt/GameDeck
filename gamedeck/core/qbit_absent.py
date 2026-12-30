"""No qBittorrent at all on this console (a fresh
Bazzite, SteamOS or CachyOS) and none set up elsewhere — at the first torrent, GameDeck installs its own static build,
rootless and verified (the same as the components page), instead of answering « set it up in the settings ». A
qBittorrent of the player's own, elsewhere on the network, is left alone."""
from .i18n import tr
from .redaction import redact_text

LOCAL = ('http://127.0.0.1', 'http://localhost', 'http://[::1]')


def reply(owner):
    """The answer to give instead of the error, or None (qBittorrent is there, is elsewhere, or could not start)."""
    try:
        if owner.qbit.binary():
            return None
        settings = getattr(owner.qbit, 'settings', None)
        url = str(((settings.get() if settings else {}).get('qbittorrent') or {}).get('url') or '')
        if url and not url.startswith(LOCAL):
            return None
        r = owner.qbit.install('auto') or {}
    except Exception as exc:
        owner._log('warning', f'qBittorrent absent, installation non lancée : {redact_text(exc)}')
        return None
    error = str(r.get('error') or '')
    running = bool(r.get('ok')) or 'cours' in error or 'under way' in error
    owner._log('info' if running else 'warning', 'qBittorrent absent : installation ' + ('lancée' if running else 'non lancée : ' + redact_text(error or '?')))
    if not running:
        return None
    return {'ok': False, 'installing': 'qbittorrent',
            'error': tr('Le téléchargeur de torrents n’était pas installé : le Catalogue l’installe (suivi dans le centre d’opérations). Le téléchargement pourra être relancé dans une minute.',
                        'The torrent downloader was not installed: the Catalog is installing it (followed in the operations centre). Start the download again in a minute.')}
