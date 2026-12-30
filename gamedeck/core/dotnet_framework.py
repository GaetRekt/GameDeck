""".NET Framework programs that Wine Mono does not run.

Phasmophobia (SteamRIP 0.19.1.0): the game, started alone, only says « Launch game using Photon Launcher ».
`Launcher.exe` (Photon Launcher, `.NETFramework,Version=v4.6.1`) closed before its menu under Wine Mono (GE-Proton 11
and UMU-Proton 10 alike). With Microsoft's .NET Framework 4.8 in the prefix — winetricks' `dotnet48`, run with the Wine
of the same Proton — the launcher showed its servers and « Connect » started the game.

Most .NET games run well with Wine Mono (XNA, MonoGame, FNA), and `dotnet48` removes Mono from the prefix: it is never
installed for them. It is installed only for a program that Wine Mono is known not to carry — a .NET Framework 4.5 or
later program built on WPF (`PresentationFramework`), or the Photon Launcher — and only when that program is the one
the game is started with. Every reading is bounded and never follows a link.
"""
import os
import re
import stat
import struct
from pathlib import Path

VERB, NAME, PRIORITY = 'dotnet48', '.NET Framework 4.8', 35
HEAD = 16 * 1024 * 1024
TARGET = re.compile(rb'\.NETFramework,Version=v(\d{1,2})\.(\d{1,2})')
WPF, PHOTON = b'\x00PresentationFramework\x00', b'\x00PhotonLauncher\x00'
CLR_DIRECTORY = 14


def _head(path, limit=HEAD):
    try:
        fd = os.open(str(path), os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_CLOEXEC', 0) | getattr(os, 'O_NONBLOCK', 0))
    except OSError:
        return b''
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return b''
        data = b''
        while len(data) < limit:
            chunk = os.read(fd, limit - len(data))
            if not chunk:
                break
            data += chunk
        return data
    except OSError:
        return b''
    finally:
        os.close(fd)


def is_clr(data):
    """A Windows program with a .NET (CLR) header: data directory 14 of its PE optional header is set."""
    try:
        if data[:2] != b'MZ':
            return False
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        if data[pe:pe + 4] != b'PE\0\0':
            return False
        optional = pe + 24
        magic = struct.unpack_from('<H', data, optional)[0]
        directories = optional + {0x10b: 96, 0x20b: 112}[magic]
        count = struct.unpack_from('<I', data, directories - 4)[0]
        if count <= CLR_DIRECTORY:
            return False
        rva, size = struct.unpack_from('<II', data, directories + CLR_DIRECTORY * 8)
        return bool(rva and size)
    except (struct.error, KeyError):
        return False


def inspect(path):
    """``{'target': (4, 6), 'wpf': bool, 'photon': bool}`` for a .NET Framework program, else None."""
    if not is_clr(_head(path, 4096)):                   # a native program costs one small read
        return None
    data = _head(path)
    if not is_clr(data):
        return None
    found = TARGET.search(data)
    return {'target': (int(found.group(1)), int(found.group(2))) if found else None, 'wpf': WPF in data, 'photon': PHOTON in data}


def needs_framework(info):
    return bool(info and info.get('target') and (4, 5) <= info['target'] < (5, 0) and (info.get('wpf') or info.get('photon')))


def is_photon_launcher(path):
    info = inspect(path)
    return bool(info and info.get('photon'))


def _program(install_dir, executable):
    if not executable or not str(executable).lower().endswith('.exe'):
        return None
    exe = Path(str(executable))
    if not exe.is_absolute():
        exe = Path(str(install_dir or '')) / exe
    return exe if not exe.is_symlink() and exe.is_file() and needs_framework(inspect(exe)) else None


def program_needs_framework(install_dir, executable):
    return _program(install_dir, executable) is not None


def item(install_dir, executable):
    """The prerequisite item for the program the game is started with, when it needs .NET Framework 4.8."""
    exe = _program(install_dir, executable)
    if exe is None:
        return None
    try:
        rel = exe.relative_to(Path(str(install_dir or ''))).as_posix()
    except ValueError:
        rel = exe.name
    return {'name': NAME, 'path': str(exe), 'args': [], 'priority': PRIORITY, 'msi': False, 'rel': rel, 'verb': VERB}


def prefix_has_framework(pfx):
    """Microsoft's runtime is in the prefix (Wine Mono writes the same registry « Release » as .NET 4.8.1: not read)."""
    root = Path(str(pfx or ''))
    log = _head(root / 'winetricks.log', 256 * 1024).decode('utf-8', 'replace').split()
    if any(re.fullmatch(r'dotnet4(?:[5-8]\d?)', word) for word in log):
        return True
    return any((root / 'drive_c/windows/Microsoft.NET' / arch / 'v4.0.30319/clr.dll').is_file() for arch in ('Framework64', 'Framework'))
