"""The picture of a map, read from the game's own archives.

« peut-être l'image de la map si possible de la récupérer aussi ». The launcher
publishes none. The games ship theirs — measured on a console: Modern Warfare 3 keeps
`images/preview_<map>.iwi` (324 × 184, plain colours) and `images/loadscreen_<map>.iwi` in `main/*.iwd`; Black Ops and
World at War keep `images/loadscreen_<map>.iwi` (1024 × 1024, DXT1); Black Ops II keeps none there (its pictures are
inside compiled archives), so its servers show none. Nothing is fetched from anywhere else and nothing is invented:
a custom map the game does not ship has no picture.

An `.iwd` is a zip; an `.iwi` is a short header — « IWi », a version, a pixel format, a width and a height — then the
pixels, the largest image last. Only what a small picture needs is decoded: one colour per 128 × 72 point. The result
is a PNG made here from those colours; no byte of the game's file reaches the screen as it is.
"""
import base64
import os
import stat
import struct
import threading
import time
import zipfile
import zlib
from pathlib import Path

WIDTH, HEIGHT = 128, 72
MAX_FILE, MAX_SIDE, MAX_ARCHIVES, MAX_NAMES = 6 * 1024 * 1024, 4096, 256, 200000
PER_CALL, KEPT, INDEX_TTL = 12, 256, 600.0
# protocol key -> the pictures the game ships for a map, the first found wins.
NAMES = {'iw5mp': ('preview_{map}', 'loadscreen_{map}'), 't5mp': ('loadscreen_{map}',), 't5sp': ('loadscreen_{map}',),
         't4mp': ('loadscreen_{map}',), 't4sp': ('loadscreen_{map}',),
         'cod4x': ('loadscreen_{map}',), 'cod2x': ('loadscreen_{map}',),   # CB Launcher's games
         'iw4x': ('preview_{map}', 'loadscreen_{map}')}
# version -> (offset of the format byte, offset of the width, length of the header)
LAYOUT = {5: (4, 6, 28), 6: (4, 6, 28), 8: (8, 10, 32), 13: (4, 6, 48)}
RAW = {1: 4, 2: 3}                    # blue, green, red (and alpha): bytes per point
BLOCK = {11: 8, 12: 16, 13: 16}       # DXT1, DXT3, DXT5: bytes per block of 4 × 4 points
_LOCK = threading.Lock()
_INDEX = {}    # game folder -> (when, {picture name: (archive, member)})
_MADE = {}     # (game folder, picture name) -> PNG bytes, or None when the file is not one this module reads


def _regular(path):
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return False


def index(root, clock=time.monotonic):
    """The map pictures of the game's archives: `{name: (archive path, member)}`; in name order, the last archive wins."""
    root = Path(root)
    with _LOCK:
        known = _INDEX.get(str(root))
        if known and clock() - known[0] < INDEX_TTL:
            return known[1]
    found = {}
    try:
        main = next((root / entry for entry in sorted(os.listdir(root)) if entry.casefold() == 'main' and stat.S_ISDIR(os.lstat(root / entry).st_mode)), None)
        archives = sorted((entry for entry in os.listdir(main) if entry.casefold().endswith('.iwd')), key=str.casefold) if main else []
    except OSError:
        archives = []
    for entry in archives[:MAX_ARCHIVES]:
        if not _regular(main / entry):
            continue
        try:
            with zipfile.ZipFile(main / entry) as archive:
                for info in archive.infolist()[:MAX_NAMES]:
                    name = info.filename.casefold()
                    if name.startswith('images/') and name.endswith('.iwi'):
                        short = name[7:-4]
                        if short.startswith(('preview_', 'loadscreen_')) and 0 < info.file_size <= MAX_FILE:
                            found[short] = (str(main / entry), info.filename)
        except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError):
            continue
    with _LOCK:
        _INDEX[str(root)] = (clock(), found)
    return found


def _565(value):
    return ((value >> 11) * 255 // 31, ((value >> 5) & 63) * 255 // 63, (value & 31) * 255 // 31)


def _block(data, at):
    """The mean colour of one DXT colour block: two colours, and sixteen choices among the four they give."""
    c0, c1, picks = struct.unpack_from('<HHI', data, at)
    a, b = _565(c0), _565(c1)
    counts = [0, 0, 0, 0]
    for _ in range(16):
        counts[picks & 3] += 1
        picks >>= 2
    if c0 > c1:
        w0, w1 = counts[0] * 3 + counts[2] * 2 + counts[3], counts[1] * 3 + counts[2] + counts[3] * 2
        return tuple((a[i] * w0 + b[i] * w1) // 48 for i in range(3))
    w0, w1 = counts[0] * 2 + counts[2], counts[1] * 2 + counts[2]      # the fourth choice is black
    return tuple((a[i] * w0 + b[i] * w1) // 32 for i in range(3))


def decode(data, width=WIDTH, height=HEIGHT):
    """`width × height` colours (bytes: red, green, blue) from an `.iwi` file, or None when it is not one read here."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 48 or data[:3] != b'IWi' or data[3] not in LAYOUT:
        return None
    at_format, at_size, header = LAYOUT[data[3]]
    kind = data[at_format]
    wide, high = struct.unpack_from('<HH', data, at_size)
    if not (16 <= wide <= MAX_SIDE and 16 <= high <= MAX_SIDE):
        return None
    out = bytearray()
    if kind in RAW:
        step, size = RAW[kind], wide * high * RAW[kind]
        start = len(data) - size          # the largest image is the last
        if start < header:
            return None
        for y in range(height):
            row = start + (y * high // height) * wide * step
            for x in range(width):
                at = row + (x * wide // width) * step
                out += bytes((data[at + 2], data[at + 1], data[at]))
        return bytes(out)
    if kind in BLOCK:
        step, across, down = BLOCK[kind], (wide + 3) // 4, (high + 3) // 4
        start = len(data) - across * down * step
        if start < header:
            return None
        colour = step - 8                 # DXT3 and DXT5 put eight bytes of transparency before the colours
        for y in range(height):
            row = start + (y * down // height) * across * step + colour
            for x in range(width):
                out += bytes(_block(data, row + (x * across // width) * step))
        return bytes(out)
    return None


def png(pixels, width=WIDTH, height=HEIGHT):
    """A PNG of `width × height` colours given as red, green, blue bytes."""
    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body) & 0xffffffff)
    rows = b''.join(b'\x00' + pixels[y * width * 3:(y + 1) * width * 3] for y in range(height))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 6)) + chunk(b'IEND', b''))


def candidates(key, game_map):
    """The picture names a map may have. The servers of the Zombies maps say `nazi_zombie_factory` (World at War) or
    `zombie_cod5_factory` (Black Ops) where the games name the picture `loadscreen_zombie_factory`."""
    maps = [game_map] + ['zombie_' + game_map[len(old):] for old in ('nazi_zombie_', 'zombie_cod5_') if game_map.startswith(old)]
    return [pattern.format(map=name) for name in maps for pattern in NAMES[key]]


def picture(root, key, game_map):
    """The PNG of this map for this client, or None: no such file in the game, or not one this module reads."""
    if key not in NAMES or not isinstance(game_map, str) or not game_map or len(game_map) > 48:
        return None    # the name is only ever looked up among the pictures the archives list: it opens no path
    known = index(root)
    for name in candidates(key, game_map.lower()):
        where = known.get(name)
        if where is None:
            continue
        with _LOCK:
            if (str(root), name) in _MADE:
                return _MADE[(str(root), name)]
        made = None
        try:
            if _regular(where[0]):
                with zipfile.ZipFile(where[0]) as archive:
                    info = archive.getinfo(where[1])
                    if 0 < info.file_size <= MAX_FILE:
                        with archive.open(info) as stream:
                            data = stream.read(MAX_FILE + 1)
                        pixels = decode(data) if len(data) <= MAX_FILE else None
                        made = png(pixels) if pixels else None
        except (OSError, ValueError, KeyError, struct.error, zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error):
            made = None
        with _LOCK:
            if len(_MADE) >= KEPT:
                _MADE.pop(next(iter(_MADE)))
            _MADE[(str(root), name)] = made
        if made:
            return made
    return None


def pictures(root, wanted):
    """`{map: 'data:image/png;base64,…'}` for at most twelve `(protocol key, map)` pairs; a map without picture is left out."""
    out = {}
    for key, game_map in list(wanted)[:PER_CALL]:
        made = picture(root, key, game_map) if root else None
        if made:
            out[game_map] = 'data:image/png;base64,' + base64.b64encode(made).decode('ascii')
    return out
