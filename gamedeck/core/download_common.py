"""Shared primitives for direct downloads.

Kept dependency-free so the public :mod:`downloads` facade can re-export the
historic helpers without duplicating transport/state code.
"""
import asyncio
import hashlib
import re

from .redaction import redact_text; from .i18n import tr
from .process_priority import background_command  # noqa: F401  (re-exported for download_transport)

_PCT = re.compile(rb"\((\d+)%\)")
FINISHED = {"complete", "cancelled", "error"}


class DownloadCancelled(RuntimeError):
    pass


class DownloadInterrupted(RuntimeError):
    """Runtime stopped while a resumable transfer was still active."""
    pass


def parse_checksum(value):
    """Accept md5/sha1/sha256/sha512 prefixed digests or a bare sha256 digest."""
    if not value:
        return None
    s = str(value).strip().lower()
    algo, _, digest = s.partition(":") if ":" in s else ("sha256", "", s)
    if algo.replace("-", "") not in {"md5", "sha1", "sha256", "sha512"} or not re.fullmatch(r"[0-9a-f]+", digest or ""):  # + md5/sha1
        raise ValueError(tr(f"Checksum non supporté : {value}", f'Unsupported checksum: {value}'))
    algo = algo.replace("-", "")
    if len(digest) != hashlib.new(algo).digest_size * 2:
        raise ValueError(tr(f"Checksum {algo} de longueur invalide", f'Checksum {algo} of invalid length'))
    return algo, digest


def file_digest(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


async def terminate_async_process(proc, term_timeout=3, kill_timeout=2):
    """Stop/reap an asyncio subprocess; never report cancellation while it lives."""
    if not proc or getattr(proc,'returncode',None) is not None:return True,''
    try:proc.terminate()
    except ProcessLookupError:return True,''
    except (OSError,RuntimeError) as exc:return False,redact_text(exc)
    try:await asyncio.wait_for(proc.wait(),term_timeout);return True,''
    except asyncio.TimeoutError:pass
    try:proc.kill()
    except ProcessLookupError:return True,''
    except (OSError,RuntimeError) as exc:return False,redact_text(exc)
    try:await asyncio.wait_for(proc.wait(),kill_timeout);return True,''
    except asyncio.TimeoutError:return False,tr('Le processus de téléchargement ne répond pas à SIGKILL', 'The download process does not answer SIGKILL')
