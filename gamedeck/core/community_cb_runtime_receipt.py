"""Metadata readiness for listing; streamed content validation before explicit use."""
import json,os
from . import community_cb_runtime_plan as plan
from .community_cb_runtime_io import Tree,regular,identity,verified
from .community_cb_asset import _replace
from .i18n import tr

NAME='.gamedeck-cb-runtime.json'
LIMIT=96*1024


def read(tree,required=False):
    try:fd=regular(tree.root,NAME,tree.uid)
    except FileNotFoundError:
        if required:raise ValueError(tr('Runtime CB absent ; reconfigurer le client', 'CB runtime missing; set the launcher up again')) from None
        return None
    try:
        if os.fstat(fd).st_size>LIMIT:raise ValueError(tr('Reçu runtime CB trop volumineux', 'CB runtime receipt too large'))
        value=json.loads(os.read(fd,LIMIT+1))
    except (ValueError,TypeError):raise ValueError(tr('Reçu runtime CB invalide ; fichier préservé', 'Invalid CB runtime receipt; file preserved')) from None
    finally:os.close(fd)
    if not isinstance(value,dict) or value.get('kind')!='gamedeck-cb-runtime' or value.get('schema')!=1 or value.get('version')!=plan.VERSION or value.get('plan_sha256')!=plan.PLAN_SHA256 or not isinstance(value.get('files'),dict):
        raise ValueError(tr('Reçu runtime CB non reconnu ; fichier préservé', 'CB runtime receipt not recognised; file preserved'))
    return value


def write(tree,rows,user):
    value={'kind':'gamedeck-cb-runtime','schema':1,'version':plan.VERSION,'plan_sha256':plan.PLAN_SHA256,'files':rows}
    raw=json.dumps(value,sort_keys=True).encode()
    if len(raw)>LIMIT:raise ValueError(tr('Budget du reçu runtime CB dépassé', 'CB runtime receipt budget exceeded'))
    tree.verify();read(tree);_replace(tree.root,NAME,raw,user);tree.verify()


def inspect(tools,pair,uid,*,verify=True,check=lambda:None):
    with Tree(tools,pair,uid) as tree:
        receipt=read(tree,True);expected=plan.files()
        if set(receipt['files'])!={row[0] for row in expected}:raise ValueError('Runtime CB incomplet')
        for row in expected:
            with tree.parent(row[0]) as parent:
                check()
                if verify:current=verified(parent,row,uid,check)
                else:
                    fd=regular(parent,row[0].rsplit('/',1)[-1],uid)
                    try:current=identity(os.fstat(fd))
                    finally:os.close(fd)
                kept=receipt['files'].get(row[0])   # compared without the device number: btrfs gives another one at each mount
                if current is None or not isinstance(kept,list) or current[1:]!=kept[1:] or current[2]!=row[1]:raise ValueError(tr('Runtime CB modifié ; reconfigurer le client', 'CB runtime changed; set the launcher up again'))
        tree.verify()
