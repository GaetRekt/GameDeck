"""Shared constants and filesystem primitives for update safety."""
from pathlib import Path
import shutil

RESERVE_BYTES = 512 * 1024 * 1024
MAX_OVERLAY_ENTRIES = 250_000
_LIST_KEYS = ("created", "backed", "touched")

def _remove_path(path: Path):
    path = Path(path)
    if path.is_symlink() or path.is_file():
        path.unlink(missing_ok=True)
    elif path.is_dir():
        shutil.rmtree(path)
