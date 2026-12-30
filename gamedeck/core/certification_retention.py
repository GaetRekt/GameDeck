"""Keep only the most recent certification runs on disk.

Each campaign owns ``<run>.json``, ``<run>.jsonl`` and ``<run>-snapshots/`` (failure
snapshots embed frontend telemetry, ~100 KiB each). They were never deleted.
"""
import shutil
from pathlib import Path

KEEP_RUNS = 5


def prune_old_runs(runs: Path, current_id: str, keep: int = KEEP_RUNS) -> list:
    try:
        runs_json = sorted((p for p in Path(runs).glob('*.json') if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []
    removed = []
    for p in runs_json[keep:]:
        rid = p.stem
        if rid == str(current_id):
            continue
        for extra in (p, p.with_suffix('.jsonl')):
            try:
                extra.unlink()
            except OSError:
                pass
        shutil.rmtree(p.parent / f'{rid}-snapshots', ignore_errors=True)
        removed.append(rid)
    return removed
