"""Bounded recognition: a GOG shell installer must never become a game launcher."""
from pathlib import Path

HEADER_LIMIT = 64 * 1024


def is_gog_installer(path):
    p = Path(path)
    try:
        if p.is_symlink() or not p.is_file():
            return False
        with p.open('rb') as stream:
            start = stream.read(11).lower()
            if not start.startswith((b'#!/bin/sh', b'#!/bin/bash')):
                return False  # Eleven bytes read: this is asked of every file without an extension.
            header = start + stream.read(HEADER_LIMIT - 11).lower()
    except OSError:
        return False
    return (header.startswith((b'#!/bin/sh', b'#!/bin/bash'))
            and all(marker in header for marker in (b'gog.com', b'makeself', b'mojosetup')))
