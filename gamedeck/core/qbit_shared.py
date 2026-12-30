"""Shared constants and crypto helpers for GameDeck's managed qBittorrent."""
import base64
import hashlib
import os

STATIC_BUILDS = {
    'x86_64': {
        'version': '5.2.3',
        'release_tag': 'release-5.2.3_v2.0.14',
        'repo': 'userdocs/qbittorrent-nox-static',
        'url': 'https://github.com/userdocs/qbittorrent-nox-static/releases/download/release-5.2.3_v2.0.14/x86_64-qbittorrent-nox',
        'asset': 'x86_64-qbittorrent-nox',
        'api': 'https://api.github.com/repos/userdocs/qbittorrent-nox-static/releases/tags/release-5.2.3_v2.0.14',
        'sha256': 'c1839caf9b7dbddee09e9a4394bb5b17dc70ecd7c3a9b45e84331d5a1389a645',
        'size': 67197440,
    },
}
SERVICE = 'gamedeck-qbittorrent.service'
MAX_BINARY = 200 * 1024 * 1024


def pbkdf2_conf_value(password: str) -> str:
    """qBittorrent WebUI\\Password_PBKDF2 (PBKDF2-HMAC-SHA512, 100k rounds)."""
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac('sha512', password.encode(), salt, 100000, 64)
    return f'"@ByteArray({base64.b64encode(salt).decode()}:{base64.b64encode(digest).decode()})"'
