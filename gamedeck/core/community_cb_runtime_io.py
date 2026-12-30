"""Owned FD-anchored CB resource data; never executes code or overwrites existing files."""
from contextlib import contextmanager,ExitStack
import hashlib,json,os,stat,uuid
from pathlib import Path
from . import community_cb_config as cfg
from .i18n import tr

FLAGS=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC


def identity(info):return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns]


def regular(parent,name,uid):
    fd=os.open(name,FLAGS,dir_fd=parent)
    info=os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=uid:
        os.close(fd);raise ValueError(tr('Ressource CB non régulière ou non détenue par l’utilisateur', 'CB resource not regular or not owned by the user'))
    return fd


def verified(parent,row,uid,check=lambda:None):
    name,size,expected,_=row
    try:fd=regular(parent,name.rsplit('/',1)[-1],uid)
    except FileNotFoundError:return None
    try:
        before=os.fstat(fd)
        if before.st_size!=size:raise ValueError(tr('Ressource CB existante différente ; fichier préservé', 'Existing CB resource differs; file preserved'))
        sha=hashlib.sha256();count=0
        with os.fdopen(fd,'rb',closefd=False) as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):
                check();count+=len(block)
                if count>size:raise ValueError(tr('Ressource CB modifiée pendant la lecture', 'CB resource changed while being read'))
                sha.update(block)
        if count!=size or sha.hexdigest()!=expected or identity(before)!=identity(os.fstat(fd)):
            raise ValueError(tr('Intégrité CB non vérifiée ; fichier préservé', 'CB integrity not verified; file preserved'))
        return identity(before)
    finally:os.close(fd)


class Tree:
    def __init__(self,tools,pair,uid,gid=None):
        self.tools=Path(tools);self.pair=pair;self.uid=uid;self.gid=gid;self.stack=ExitStack();self.chain=[]
    def _dir(self,parent,name,create=False):
        if create:
            try:os.mkdir(name,0o700,dir_fd=parent)
            except FileExistsError:pass
            else:
                if os.geteuid()==0:os.chown(name,self.uid,self.gid,dir_fd=parent,follow_symlinks=False)
        fd=os.open(name,FLAGS|os.O_DIRECTORY,dir_fd=parent);self.stack.callback(os.close,fd)
        if os.fstat(fd).st_uid!=self.uid:raise ValueError(tr('Dossier runtime CB non détenu par l’utilisateur', 'CB runtime folder not owned by the user'))
        return fd
    def __enter__(self):
        try:
            fd=self._dir(None,str(self.tools));self.chain.append((None,str(self.tools),fd))
            for name in ('community-cb-associations',self.pair):
                child=self._dir(fd,name);self.chain.append((fd,name,child));fd=child
            receipt=regular(fd,'receipt.json',self.uid)
            try:
                if os.fstat(receipt).st_size>4096:raise ValueError(tr('Reçu CB invalide', 'Invalid CB receipt'))
                value=json.loads(os.read(receipt,4097))
            finally:os.close(receipt)
            if value!={'kind':'gamedeck-cb-workspace','schema':1,'pair_id':self.pair,'version':cfg.VERSION,'sha256':cfg.ASSET_SHA256}:raise ValueError(tr('Espace CB non reconnu', 'CB space not recognised'))
            self.root=self._dir(fd,'cbservers');self.chain.append((fd,'cbservers',self.root));return self
        except BaseException:self.stack.close();raise
    def __exit__(self,*args):self.stack.close()
    def verify(self):
        for parent,name,fd in self.chain:
            info=os.stat(name,dir_fd=parent,follow_symlinks=False);held=os.fstat(fd)
            if not stat.S_ISDIR(info.st_mode) or (info.st_dev,info.st_ino)!=(held.st_dev,held.st_ino):raise ValueError(tr('Espace runtime CB déplacé', 'CB runtime space moved'))
    @contextmanager
    def parent(self,name,create=False):
        # A separate stack per call makes independent resource workers safe.
        temporary=Tree(self.tools,self.pair,self.uid,self.gid)
        try:
            fd=self.root
            for part in name.split('/')[:-1]:fd=temporary._dir(fd,part,create)
            yield fd
        finally:temporary.stack.close()


def publish(tree,parent,row,source,check,commit):
    name=row[0].rsplit('/',1)[-1];temp='.'+name+'.'+uuid.uuid4().hex+'.tmp'
    fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
    try:
        with os.fdopen(fd,'wb') as out,Path(source).open('rb') as stream:
            count=0
            for block in iter(lambda:stream.read(1024*1024),b''):
                check();count+=len(block)
                if count>row[1]:raise ValueError(tr('Budget de ressource CB dépassé', 'CB resource budget exceeded'))
                out.write(block)
            out.flush();os.fsync(out.fileno())
            if os.geteuid()==0:os.fchown(out.fileno(),tree.uid,tree.gid)
        verified(parent,(temp,*row[1:]),tree.uid,check)
        with commit:
            check();tree.verify()
            try:os.link(temp,name,src_dir_fd=parent,dst_dir_fd=parent,follow_symlinks=False)
            except FileExistsError:pass  # Compared below without holding the commit lock.
        os.unlink(temp,dir_fd=parent)  # Removing the temporary link changes ctime.
        return verified(parent,row,tree.uid,check)
    finally:
        try:os.unlink(temp,dir_fd=parent)
        except FileNotFoundError:pass
