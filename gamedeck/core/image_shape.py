"""Width and height from an image's first bytes (PNG, JPEG, WebP), and whether a file is landscape.

1 499 of 20 131 portrait slots
(`<id>p.*`) of the Steam library held a landscape picture (460x215 Steam headers, 600x338, 960x310, 1280x720): a source
had declared a header as its cover, and GameDeck set it as the portrait slot as it came."""
import os
import struct


def image_size(data: bytes):
    if data[:8] == b'\x89PNG\r\n\x1a\n' and len(data) >= 24:
        return struct.unpack('>II', data[16:24])
    if data[:3] == b'\xff\xd8\xff':
        i = 2
        while i + 9 <= len(data):
            if data[i] != 0xFF: i += 1; continue
            marker = data[i + 1]
            if marker in (0xD8, 0x01, 0xFF) or 0xD0 <= marker <= 0xD7: i += 1 if marker == 0xFF else 2; continue
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack('>HH', data[i + 5:i + 9]); return width, height
            i += 2 + struct.unpack('>H', data[i + 2:i + 4])[0]
        return None
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP' and len(data) >= 30:
        chunk = data[12:16]
        if chunk == b'VP8X': return 1 + int.from_bytes(data[24:27], 'little'), 1 + int.from_bytes(data[27:30], 'little')
        if chunk == b'VP8 ': width, height = struct.unpack('<HH', data[26:30]); return width & 0x3FFF, height & 0x3FFF
        if chunk == b'VP8L': bits = int.from_bytes(data[21:25], 'little'); return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return None


def is_landscape_file(path, limit=262144) -> bool:
    """True for a picture clearly wider than tall; unreadable or unknown files are not judged."""
    try:
        with open(path, 'rb') as handle: size = image_size(handle.read(limit))
    except OSError:
        return False
    return bool(size) and size[0] > size[1] * 1.05


def measure_file(path, limit=262144):
    """(width, height, bytes on disk, 'png' or 'lossy') of a picture, None when it cannot be read or sized."""
    try:
        with open(path, 'rb') as handle: head = handle.read(limit)
        nbytes = os.path.getsize(path)
    except OSError:
        return None
    size = image_size(head)
    if not size or size[0] <= 0 or size[1] <= 0: return None
    return size[0], size[1], nbytes, 'png' if head[:8] == b'\x89PNG\r\n\x1a\n' else 'lossy'


def generated_veil(width, height, nbytes, fmt) -> bool:
    """A store page's generated background: a 16:9 screen of the game blurred under a blue-grey veil, almost empty.
    Fourteen shortcuts wore one as their hero (1280 × 719 or 1278 × 720, 150 to 230 KB once saved as PNG, 15 KB as the
    source's WebP). Real 16:9 artworks weigh several times more per pixel: 0.7 to 1.9 bytes as PNG, 0.15 as WebP."""
    if not (width > 0 and height > 0 and 1.6 <= width / height <= 1.95): return False
    return nbytes / (width * height) < (0.45 if fmt == 'png' else 0.05)


def unfit_hero_file(path, limit=262144) -> bool:
    """A 300 × 450 cover was stretched over the whole screen as a game's background (Borderlands 2), and a blurred
    store background stood in for others. True only for a picture of known size narrower than 1.3 : 1, under 1 200 px
    wide, or a generated veil."""
    m = measure_file(path, limit)
    if not m: return False
    width, height, nbytes, fmt = m
    return width < 1200 or width / height < 1.3 or generated_veil(width, height, nbytes, fmt)


def narrow_hero_file(path, limit=262144) -> bool:
    """A hero of known size Steam has to crop hard: a 16:9 picture shown in its 3.1 : 1 band."""
    m = measure_file(path, limit)
    return bool(m) and m[0] / m[1] < 2.2


def off_ratio_cover_file(path, limit=262144) -> bool:
    """A portrait of known size wider than 2:3 (a 3:4 box cover): Steam crops or bands it in its 2:3 slot."""
    m = measure_file(path, limit)
    return bool(m) and m[0] / m[1] > 0.7
