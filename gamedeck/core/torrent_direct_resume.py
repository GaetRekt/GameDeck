"""Small restart/migration helpers for direct multipart transfers."""
import shutil
import uuid
from pathlib import Path

from .download_common import file_digest, parse_checksum
from .download_hold import leftovers


def cleanup_legacy_direct_subdirs(save):
    """Remove older per-volume DownloadManager directories inside one job staging root."""
    save=Path(save)
    try:
        children=list(save.iterdir())
    except OSError:
        return 0
    removed=0
    for child in children:
        if not child.is_dir() or not child.name.startswith('.gamedeck-'):
            continue
        try:uuid.UUID(child.name[len('.gamedeck-'):])
        except (ValueError,AttributeError):continue
        shutil.rmtree(child,ignore_errors=True);removed+=1
    return removed


def completed_direct_path(save, part, completed):
    """Return a completed sibling volume only after size and optional hash validation."""
    part=part or {};path=Path(save)/str(part.get('filename') or '')
    done=(completed or {}).get(path.name) if isinstance(completed,dict) else None
    try:
        expected=int((done or {}).get('size') or 0) if isinstance(done,dict) else 0
        actual=path.stat().st_size if path.is_file() else -1
    except (OSError,TypeError,ValueError):
        return None
    if expected<=0 or actual!=expected:return None
    checksum=part.get('checksum')
    if checksum:
        try:
            algo,digest=parse_checksum(checksum)
            if file_digest(path,algo)!=digest:return None
        except (OSError,ValueError):return None
    return path


def discard_invalid_completed(save, part, completed):
    """Forget and remove one previously-complete volume that failed revalidation."""
    completed=dict(completed or {}) if isinstance(completed,dict) else {}
    filename=str((part or {}).get('filename') or '')
    if filename not in completed:return completed,False
    completed.pop(filename,None)
    target=Path(save)/filename
    for leftover in leftovers(target):
        try:leftover.unlink()
        except OSError:pass
    return completed,True

