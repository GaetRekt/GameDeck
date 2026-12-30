"""Acquire only reviewed missing CB resources; bounded streaming, cancellation and reuse."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import os
import threading
from . import community_cb_runtime_plan as plan,community_cb_runtime_receipt as receipt
from .community_cb_runtime_io import Tree,verified,publish
from .managed_runtime_workspace import Workspace
from .runtime_metrics import observed,count
from .i18n import tr


@observed('community.cb.runtime.prepare',memory=True)
def prepare(manager,pair):
    user=manager.user;uid=user.uid if user else os.geteuid();gid=user.gid if user else os.getegid()
    if not uid:raise ValueError(tr('Utilisateur runtime CB requis', 'CB runtime user required'))
    rows=plan.files();reused={};missing=[];check=manager._check_running
    with Tree(manager.tools,pair,uid,gid) as tree:
        receipt.read(tree);check()
        # Refuse any differing unmanaged file before the first network operation.
        for row in rows:
            check()
            try:
                with tree.parent(row[0]) as parent:found=verified(parent,row,uid,check)
            except FileNotFoundError:found=None
            if found:reused[row[0]]=found
            else:missing.append(row)
        abort=threading.Event()
        def active():
            check()
            if abort.is_set():raise RuntimeError(tr('Préparation runtime CB interrompue', 'CB runtime preparation interrupted'))
        count('community.cb.runtime.reused',len(reused))
        with Workspace(manager.tools,'.community-cb-runtime-') as work:
            def acquire(item):
                try:
                    index,row=item;active();target=work.path/str(index)
                    url=plan.BASES[row[3]]+plan.COMMIT+'/updater/cb-launcher/'+quote(row[0],safe='/')
                    manager._download_https(url,target,timeout=45,max_bytes=row[1]);work.verify();active()
                    count('community.cb.runtime.downloaded');count('community.cb.runtime.bytes',row[1])
                    with tree.parent(row[0],create=True) as parent:
                        return row[0],publish(tree,parent,row,target,active,manager._commit_lock)
                except BaseException:abort.set();raise
            with ThreadPoolExecutor(max_workers=4,thread_name_prefix='gd-cb-resource') as pool:
                for name,stamp in pool.map(acquire,enumerate(missing)):reused[name]=stamp
        with manager._commit_lock:
            check();tree.verify();receipt.write(tree,reused,user)
    receipt.inspect(manager.tools,pair,uid)
    return {'files':len(rows),'downloaded':len(missing),'reused':len(rows)-len(missing),'bytes':sum(r[1] for r in missing)}
