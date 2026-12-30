"""Native extraction of a YAD Simple Installer payload.

GameDeck normally runs the installer's own ``-e`` (extract) mode. That mode pipes the
embedded archive through ``$pv`` and ``tar -I "$zstd"``; ``pv`` is not installed by
default on CachyOS/Arch, so the script can fail before extracting anything. When it
fails, GameDeck extracts the *same* payload itself:

* the archive is the last ``arcsz`` bytes of the file (YSI header), and must start with
  the zstd frame magic, otherwise nothing is attempted;
* only system ``tar`` + ``zstd`` run, as the Decky user — the third-party script is not
  executed at all on this path;
* GNU tar refuses ``..`` members, makes absolute names relative and does not write
  through symlinks; ``--no-same-owner`` keeps files owned by the user.
Progress is exact (bytes fed to tar / archive size), no ``pv`` needed.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from .process_priority import background_command
from .i18n import tr

ZSTD_MAGIC = b'\x28\xb5\x2f\xfd'
ZSTD_SKIPPABLE_MIN = 0x184D2A50
ZSTD_SKIPPABLE_MAX = 0x184D2A5F

def _zstd_magic(raw: bytes) -> bool:
    if raw == ZSTD_MAGIC:return True
    if len(raw) != 4:return False
    value=int.from_bytes(raw,'little')
    return ZSTD_SKIPPABLE_MIN <= value <= ZSTD_SKIPPABLE_MAX
CHUNK = 4 * 1024 * 1024


def native_plan_status(path, info):
    """Return (plan, reason); reason is diagnostic-only and contains no secret data."""
    try:
        p=Path(path); size=p.stat().st_size; length=int((info or {}).get('archive_size') or 0)
        if length <= 0 or length > size:return None,'archive-size-invalid'
        with p.open('rb') as fh:
            fh.seek(size-length); magic=fh.read(4)
        if not _zstd_magic(magic):return None,f'payload-magic-{magic.hex() or "empty"}'
    except (OSError,ValueError,TypeError):return None,'payload-unreadable'
    tar=shutil.which('tar'); zstd=shutil.which('zstd') or shutil.which('unzstd')
    if not tar:return None,'tar-missing'
    if not zstd:return None,'zstd-missing'
    return {'offset':size-length,'length':length,'tar':tar,'zstd':zstd},'ok'

def native_plan(path, info) -> dict | None:
    """Describe the embedded tar.zst payload, or None when it cannot be extracted natively."""
    return native_plan_status(path,info)[0]


def extract(path, plan, work_base, *, popen=subprocess.Popen, on_progress=None, cancelled=None, register=None):
    """Feed the payload to ``tar -I zstd -x`` in ``work_base``; raise RuntimeError on failure."""
    cmd = background_command([plan['tar'], '-I', plan['zstd'], '-x', '-f', '-', '-C', str(work_base), '--no-same-owner'])
    with tempfile.TemporaryFile() as err:
        proc = popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=err, start_new_session=True)
        if register:
            register(proc)
        fed, last = 0, -1.0
        try:
            with open(path, 'rb') as fh:
                fh.seek(plan['offset'])
                remaining = int(plan['length'])
                while remaining > 0:
                    if cancelled and cancelled():
                        proc.kill()
                        proc.wait()
                        raise RuntimeError(tr('Extraction annulée', 'Extraction cancelled'))
                    chunk = fh.read(min(CHUNK, remaining))
                    if not chunk:
                        break
                    proc.stdin.write(chunk)
                    fed += len(chunk)
                    remaining -= len(chunk)
                    pct = fed * 100.0 / max(1, int(plan['length']))
                    if on_progress and pct - last >= 0.5:
                        last = pct
                        on_progress(pct)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        rc = proc.wait()
        if rc != 0:
            err.seek(0)
            detail = err.read()[-600:].decode('utf-8', 'replace').strip().splitlines()
            raise RuntimeError(tr(f"Extraction directe YSI échouée (tar {rc}){' : ' + detail[-1] if detail else ''}", f"Direct YSI extraction failed (tar {rc}){': ' + detail[-1] if detail else ''}"))
    return {'ok': True, 'bytes': fed}


__all__ = ['native_plan', 'native_plan_status', 'extract', 'ZSTD_MAGIC']
