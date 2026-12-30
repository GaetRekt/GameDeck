"""Shared constants/helpers for GameDeck release metadata parsing."""
import re

ARCHIVE_EXTENSIONS = (
    ".tar.gz", ".tar.xz", ".tar.bz2", ".appimage", ".exe", ".msi",
    ".run", ".sh", ".zip", ".rar", ".7z", ".tar"
)

_GENERIC_FILE_TITLES = {"setup", "installer", "install", "game", "download"}

_MULTI_SPACE = re.compile(r"\s+")

def _norm_spaces(value):
    return _MULTI_SPACE.sub(" ", str(value or "")).strip(" -_.,;")
