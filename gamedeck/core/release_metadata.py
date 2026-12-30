"""Public compatibility facade for release metadata.

Implementation is split by concern so provider parsing, title identity and rich
release traits can evolve independently without changing historical imports.
"""
from .release_metadata_shared import ARCHIVE_EXTENSIONS
from .release_metadata_transport import (
    first_uri, magnet_fields, transport_fingerprint, extract_artwork,
)
from .release_metadata_title import (
    clean_release_title, clean_canonical_title, match_title_variant, extract_version, infer_runner,
)
from .release_metadata_identity import (
    looks_like_non_title, looks_like_placeholder_title, identity_title,
    normalize_match_name, numeric_title_tokens, steam_appid_from_canonical,
)
from .release_metadata_parser import parse_release
from .release_metadata_traits import extract_release_traits

__all__ = [
    "ARCHIVE_EXTENSIONS", "first_uri", "magnet_fields", "transport_fingerprint",
    "extract_artwork", "clean_release_title", "clean_canonical_title", "match_title_variant",
    "extract_version", "infer_runner", "looks_like_non_title",
    "looks_like_placeholder_title", "identity_title", "normalize_match_name",
    "numeric_title_tokens", "steam_appid_from_canonical", "parse_release", "extract_release_traits",
]
