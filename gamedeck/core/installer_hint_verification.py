"""Verify the selected internal installer, without inferring engine capabilities."""
import hashlib
import os
import re
import stat
from pathlib import Path
from .transport_uri import torrent_btih


def verify_hint(job, selected):
    hint=job.get('installer_hints') or job.get('release_installer_hints')
    if not isinstance(hint,dict):return None
    app=hint.get('applicability') or {}
    out={'state':'unbound','reported_format':hint.get('format'),'unattended_verified':False,'recipe_provided':False}
    if not job.get('release_id') or app.get('release_id')!=job['release_id'] or app.get('canonical_game_id')!=job.get('canonical_game_id') or app.get('source')!=job.get('origin_source') or (app.get('version') or None)!=(job.get('version') or None):return out
    selected=Path(selected)
    wanted=app.get('installerName')
    if wanted and selected.name.casefold()!=str(wanted).casefold():return {**out,'state':'different_file'}
    expected=str(app.get('installerSha256') or '')
    if expected:
        if not re.fullmatch('[0-9a-f]{64}',expected):return out
        try:
            fd=os.open(selected,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
            with os.fdopen(fd,'rb') as stream:
                before=os.fstat(stream.fileno())
                if not stat.S_ISREG(before.st_mode):return out
                h=hashlib.sha256()
                for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
                after=os.fstat(stream.fileno())
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):return {**out,'state':'changed_file'}
            matched=h.hexdigest()==expected
            return {**out,'state':'payload_matched' if matched else 'payload_mismatch','sha256_verified':matched}
        except OSError:return {**out,'state':'unreadable_file'}
    claimed=set(app.get('uriIds') or [])
    actual=torrent_btih(job.get('uri') or '')
    if actual and 'btih:'+actual in claimed:return {**out,'state':'transport_only','payload_format_verified':False}
    return out
