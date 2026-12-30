"""Reviewed CB3.6.2 runtime metadata, never an executable recipe from a remote feed."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path,PurePosixPath
import re
from .i18n import tr

VERSION='3.6.2'
COMMIT='42bc17bae3869a5c7740ea7fa7267a5e8420f462'
PLAN_SHA256='0f52caae26c45fed4edda4f0248b53447231c6971d6c00303ee77c29d0396e03'
PLAN_PATH=Path(__file__).with_name('community_cb_runtime_manifest.json')
BASES={'raw':'https://raw.githubusercontent.com/CBServers/updater/',
       'lfs':'https://media.githubusercontent.com/media/CBServers/updater/'}


def decode(raw,expected_sha):
    if len(raw)>64*1024 or hashlib.sha256(raw).hexdigest()!=expected_sha:raise ValueError(tr('Manifeste runtime CB non vérifié', 'CB runtime manifest not verified'))
    value=json.loads(raw)
    if not isinstance(value,dict) or value.get('schema')!=1 or value.get('client_version')!=VERSION or value.get('updater_commit')!=COMMIT:
        raise ValueError(tr('Version du runtime CB non reconnue', 'CB runtime version not recognised'))
    files=value.get('files')
    if not isinstance(files,list) or len(files)!=145:raise ValueError(tr('Liste runtime CB incomplète', 'Incomplete CB runtime list'))
    rows=[];seen=set();total=0
    for row in files:
        if not isinstance(row,dict):raise ValueError(tr('Fichier runtime CB invalide', 'Invalid CB runtime file'))
        name=row.get('path');size=row.get('bytes');sha=row.get('sha256');transport=row.get('transport')
        if not isinstance(name,str) or len(name)>240 or not re.fullmatch(r'[a-zA-Z0-9_./ -]+',name):raise ValueError(tr('Chemin runtime CB invalide', 'Invalid CB runtime path'))
        parts=PurePosixPath(name).parts
        if name.startswith('/') or not parts or parts[0] not in ('data','manifest') or any(p in ('.','..','') for p in name.split('/')) or name.casefold() in seen:
            raise ValueError(tr('Chemin runtime CB ambigu ou non sûr', 'Ambiguous or unsafe CB runtime path'))
        if type(size)is not int or not 0<size<=256*1024*1024 or not isinstance(sha,str) or not re.fullmatch('[a-f0-9]{64}',sha) or transport not in BASES:
            raise ValueError(tr('Intégrité runtime CB invalide', 'Invalid CB runtime integrity'))
        seen.add(name.casefold());total+=size;rows.append((name,size,sha,transport))
    if total>512*1024*1024:raise ValueError(tr('Budget runtime CB dépassé', 'CB runtime budget exceeded'))
    return tuple(rows)


@lru_cache(maxsize=1)
def files():
    if PLAN_PATH.is_symlink():raise ValueError(tr('Manifeste runtime CB lié refusé', 'Linked CB runtime manifest refused'))
    return decode(PLAN_PATH.read_bytes(),PLAN_SHA256)
