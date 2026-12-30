"""Declared checksums: the documented source format is « sha256:<64 hex> », older data holds a bare digest."""
from .download_checksum import parse_checksum


def sha256_digest(value):
    """Bare lowercase SHA-256 digest of a declared checksum, or '' when it is absent, malformed or another algorithm."""
    try:
        parsed = parse_checksum(value if isinstance(value, str) else '')
    except ValueError:
        return ''
    return parsed[1].lower() if parsed and parsed[0] == 'sha256' and len(parsed[1]) == 64 else ''
