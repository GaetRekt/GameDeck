"""Exclude owned community wrappers from game adoption, without opening a catalogue."""
from pathlib import Path
import re
from .steam_native_paths import _path


def is_community_launcher(value,launcher_dir):
    if not launcher_dir:return False
    raw=str(value or '').strip()
    for _ in range(2):
        if len(raw)>=2 and raw.startswith('"') and raw.endswith('"'):raw=raw[1:-1]
    exe=_path(raw)
    if exe is None:return False
    try:
        exe=exe.resolve();root=Path(launcher_dir).resolve()
        return bool(re.fullmatch(r'community-[0-9a-f]{24}\.sh',exe.name) and root in exe.parents)
    except (OSError,RuntimeError):return False
