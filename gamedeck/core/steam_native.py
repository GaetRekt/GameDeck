"""Stable Steam-native adoption/matching façade."""
from .steam_native_paths import (
    _unquote, _path, _resolved, is_launcher_executable, unsafe_install_root,
    choose_install_root, adopted_game_id, LAUNCHER_NAMES, SYSTEM_PREFIXES, HOME_CONTAINERS, SHARED_LAUNCHER_DIR_NAMES,
)
from .steam_native_version import detect_version
from .steam_native_match import build_match_index, _bound, match_catalog

__all__ = [
    '_unquote','_path','_resolved','is_launcher_executable','unsafe_install_root',
    'choose_install_root','adopted_game_id','detect_version','build_match_index','_bound','match_catalog',
    'LAUNCHER_NAMES','SYSTEM_PREFIXES','HOME_CONTAINERS','SHARED_LAUNCHER_DIR_NAMES',
]
