from __future__ import annotations
import re
from pathlib import Path

MAX_HEADER = 256 * 1024
_SIG = re.compile(r"YAD Simple Installer script version\s+([^\r\n]+)", re.I)

def _assign_q(text,key):
    m=re.search(rf'(?m)^\s*{re.escape(key)}="([^"\r\n]*)"\s*$',text)
    return m.group(1).strip() if m else ""

def _assign_num(text,key):
    m=re.search(rf'(?m)^\s*{re.escape(key)}=(\d+)\s*$',text)
    return int(m.group(1)) if m else 0

def _assign_text(text,key):
    quoted=_assign_q(text,key)
    if quoted: return quoted
    m=re.search(rf'(?m)^\s*{re.escape(key)}=([^\s#\r\n]+)\s*$',text)
    return m.group(1).strip() if m else ""

def _clean_app(value):
    value=str(value or "").strip()
    if not value or value in {".",".."} or "/" in value or "\\" in value or "\x00" in value:
        return ""
    return value[:240]

def inspect_ysi(path):
    p=Path(path)
    try:
        if not p.is_file(): return None
        with p.open("rb") as f: raw=f.read(MAX_HEADER)
    except OSError:
        return None
    text=raw.decode("utf-8",errors="replace")
    sig=_SIG.search(text)
    if not sig: return None
    app=_clean_app(_assign_q(text,"app"))
    if not app: return None
    lm=re.search(r'(?m)^\s*Exec="\$1/\$app/([^"\r\n]+)"\s*$',text)
    launcher=(lm.group(1).strip() if lm else "start").replace("\\","/").lstrip("./")
    if not launcher or ".." in Path(launcher).parts or Path(launcher).is_absolute():
        launcher="start"
    supports_extract=bool(re.search(r"(?m)^\s*-e\)\s*$",text) and "tail -c $arcsz" in text and "tar -I" in text and "$zstd" in text)
    return {
        "format":"ysi",
        "name":app,
        "package_version":_assign_q(text,"ver"),
        "installer_version":sig.group(1).strip(),
        "app_url":_assign_text(text,"appurl"),
        "installed_size":_assign_num(text,"appsz"),
        "archive_size":_assign_num(text,"arcsz"),
        "header_size":_assign_num(text,"ysisz"),
        "launcher":launcher,
        "supports_extract":supports_extract,
        "progress_protocol":"pv-numeric" if "$pv -n -s $arcsz" in text else ("pv-percent" if "$pv -s $arcsz" in text else "unknown"),
    }

_ANSI=re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_PERCENT=re.compile(r"(?<!\d)(100(?:\.0+)?|\d{1,2}(?:\.\d+)?)\s*%")
_ETA=re.compile(r"\bETA\s+([0-9:]+)",re.I)
_NUMERIC_PERCENT=re.compile(r"(?m)^\s*(100(?:\.0+)?|\d{1,2}(?:\.\d+)?)\s*$")

def parse_progress_text(text,numeric=False):
    clean=_ANSI.sub("",str(text or "")).replace("\r","\n")
    out={}
    matches=(_NUMERIC_PERCENT if numeric else _PERCENT).findall(clean)
    if matches:
        try: out["progress"]=max(0.0,min(100.0,float(matches[-1])))
        except ValueError: pass
    eta=_ETA.findall(clean)
    if eta: out["eta_text"]=eta[-1]
    lines=[x.strip() for x in clean.splitlines() if x.strip() and not (numeric and _NUMERIC_PERCENT.fullmatch(x))]
    if lines: out["message"]=lines[-1][-240:]
    return out
