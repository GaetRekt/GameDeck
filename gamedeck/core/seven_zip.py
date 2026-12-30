"""Pinned official Linux archive tool; no host package-manager dependency."""
import os
import platform
from pathlib import Path

VERSION='26.06'
# Official ip7z/7zip release asset digests verified.
ASSETS={
    'x64':('7z2606-linux-x64.tar.xz','2b539cf067b2ad48e1baa5093dbaa8818b73542d1222a0ffde9dc5f2922ea62e'),
    'arm64':('7z2606-linux-arm64.tar.xz','edcc408aacce77da5223728f2eceb5e9f6dc713b8a9df934ad21e2a7f7560627'),
}

def asset_for_host():
    if platform.system()!='Linux':return None
    arch={'x86_64':'x64','amd64':'x64','aarch64':'arm64','arm64':'arm64'}.get(platform.machine().lower())
    return ASSETS.get(arch)

def managed_path(home):
    return Path(home)/'.local/share/gamedeck/tools/7zip/7zz'

def managed_binary(home):
    candidate=managed_path(home)
    try:return str(candidate) if candidate.is_file() and not candidate.is_symlink() and os.access(candidate,os.X_OK) else None
    except OSError:return None
