import ipaddress
import shutil
from pathlib import Path

from .butlerd_common import ButlerdError
from ..core.i18n import tr


def _loopback_endpoint(address: str) -> tuple[str, int]:
    """Parse butlerd's listen address and refuse non-loopback endpoints."""
    raw = str(address or '').strip()
    if not raw:
        raise ButlerdError(tr('Adresse butlerd TCP vide', 'Empty butlerd TCP address'))
    host = ''
    port_text = ''
    if raw.startswith('['):
        end = raw.find(']')
        if end <= 1 or end + 1 >= len(raw) or raw[end + 1] != ':':
            raise ButlerdError(tr('Adresse butlerd TCP invalide', 'Invalid butlerd TCP address'))
        host, port_text = raw[1:end], raw[end + 2:]
    else:
        if ':' not in raw:
            raise ButlerdError(tr('Adresse butlerd TCP invalide', 'Invalid butlerd TCP address'))
        host, port_text = raw.rsplit(':', 1)
    try:
        port = int(port_text)
    except (TypeError, ValueError) as exc:
        raise ButlerdError(tr('Port butlerd TCP invalide', 'Invalid butlerd TCP port')) from exc
    if not (1 <= port <= 65535):
        raise ButlerdError(tr('Port butlerd TCP invalide', 'Invalid butlerd TCP port'))
    normalized = host.strip().lower()
    if normalized == 'localhost':
        return host, port
    try:
        ip = ipaddress.ip_address(normalized)
    except ValueError as exc:
        raise ButlerdError(tr('Adresse butlerd TCP non locale refusée', 'Non-local butlerd TCP address refused')) from exc
    if not ip.is_loopback:
        raise ButlerdError(tr('Adresse butlerd TCP non locale refusée', 'Non-local butlerd TCP address refused'))
    return host, port


def _expand_user_path(home: Path, value: str) -> Path:
    value = str(value or '').strip()
    if value == '~':
        return Path(home)
    if value.startswith('~/'):
        return Path(home) / value[2:]
    return Path(value).expanduser()


def locate_butler(home: Path, configured: str = ''):
    if configured:
        p = _expand_user_path(Path(home), configured)
        if p.is_file():
            return str(p)
    found = shutil.which('butler')
    if found:
        return found
    home = Path(home)
    managed = home / '.local/bin/butler'
    if managed.is_file():
        return str(managed)
    roots = [home / '.config/itch/broth/butler', home / '.var/app/io.itch.itch/config/itch/broth/butler']
    for base in roots:
        chosen = base / '.chosen-version'
        if chosen.exists():
            try:
                from ..core.user_context import active
                from ..core.user_io import safe_read_text
                v = safe_read_text(chosen, ctx=active(), max_bytes=4096, encoding='utf-8').strip()
                p = base / 'versions' / v / 'butler'
                if p.is_file():
                    return str(p)
            except Exception:
                pass
        versions = base / 'versions'
        if versions.is_dir():
            candidates = sorted((p / 'butler' for p in versions.iterdir() if (p / 'butler').is_file()), reverse=True)
            if candidates:
                return str(candidates[0])
    return ''
