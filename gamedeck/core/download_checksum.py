"""Checksums GameDeck can verify, from sources that also publish non-file identifiers."""
from .download_common import parse_checksum


def verifiable_checksum(value):
    """Normalised ``algo:digest`` when GameDeck can verify it, else ''.

    Sources also publish identifiers that are not file hashes (``btih:``
    info-hashes, CRCs, truncated digests). Those must never abort a direct download as
    "Checksum non supporté"; a real md5/sha1/sha256/sha512 digest is still verified."""
    try:
        parsed = parse_checksum(value)
    except ValueError:
        return ""
    return f"{parsed[0]}:{parsed[1]}" if parsed else ""
