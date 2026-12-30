"""Numeric verification stages; never retain game data, URLs or exceptions."""
import asyncio
import hashlib
from ..core.runtime_metrics import span
from ..core.user_io import safe_open_read_binary


async def verify_thread(stage, function, *args, **kwargs):
    with span('verify.' + stage):
        return await asyncio.to_thread(function, *args, **kwargs)


async def verify_async(stage, awaitable):
    with span('verify.' + stage):
        return await awaitable


def file_sha256(path):
    digest = hashlib.sha256()
    with safe_open_read_binary(path) as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()
