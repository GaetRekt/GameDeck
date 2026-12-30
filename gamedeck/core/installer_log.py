"""Read a bounded regular log without following links or waiting on a FIFO."""
import os
import stat

MAX_LOG_TAIL_BYTES = 65536


def log_text(path, offset=0, identity=None):
    if type(offset) is not int or offset < 0: return ''
    def opener(name, flags):
        return os.open(name, flags | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
    try:
        with open(path, 'rb', opener=opener) as stream:
            current = os.fstat(stream.fileno())
            if not stat.S_ISREG(current.st_mode) or current.st_size < offset: return ''
            if identity is not None and (current.st_dev, current.st_ino) != tuple(identity): return ''
            marker = stream.read(2)
            start = max(offset, current.st_size - MAX_LOG_TAIL_BYTES)
            if marker in (b'\xff\xfe', b'\xfe\xff'): start += start % 2
            stream.seek(start)
            data = stream.read(MAX_LOG_TAIL_BYTES)
        encoding = 'utf-16-le' if marker == b'\xff\xfe' else 'utf-16-be' if marker == b'\xfe\xff' else 'utf-8'
        return data.decode(encoding, errors='replace')
    except (OSError, ValueError, TypeError): return ''
