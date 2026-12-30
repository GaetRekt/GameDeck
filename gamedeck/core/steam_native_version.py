import json
import re
from pathlib import Path
from .user_io import safe_read_text

_VERSION_RE = re.compile(r'(?<!\d)(\d{1,4}(?:\.\d{1,5}){1,3}(?:[-+._][A-Za-z0-9.-]+)?)(?!\d)')


def detect_version(root, executable=None):
    """Conservative local version detection for an adopted installation."""
    root=Path(root) if root else None;exe=Path(executable) if executable else None;candidates=[]
    if root and root.is_dir():
        for name in ('version.txt','VERSION','version','build.txt','build-version.txt','game.version'):
            q=root/name
            if q.is_file() and q.stat().st_size<=128*1024:
                try:text=safe_read_text(q,max_bytes=128*1024,encoding='utf-8',errors='replace')[:4096]
                except OSError:continue
                m=_VERSION_RE.search(text)
                if m:return {'version':m.group(1),'method':f'file:{name}','confidence':0.98}
        for q in list(root.glob('goggame-*.info'))[:8]:
            try:doc=json.loads(safe_read_text(q,max_bytes=4*1024*1024,encoding='utf-8',errors='replace'))
            except Exception:continue
            for key in ('version','buildVersion','productVersion'):
                m=_VERSION_RE.search(str(doc.get(key) or ''))
                if m:return {'version':m.group(1),'method':f'gog:{key}','confidence':0.98}
    for value,method in ((str(root.name) if root else '','folder'),(exe.stem if exe else '','executable')):
        m=_VERSION_RE.search(value)
        if m:candidates.append({'version':m.group(1),'method':method,'confidence':0.82})
    return candidates[0] if candidates else {'version':'','method':'unknown','confidence':0.0}
