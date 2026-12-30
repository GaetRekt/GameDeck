import functools
import hashlib
import re
import unicodedata
from .catalog_match import _title_compatible, catalog_search_title, release_matches_game, release_set_aside, trusted_game_title
from .title_lookalikes import latin_lookalikes
from .title_scripts import sort_key  # noqa: F401 — where a title stands in the catalogue; imported from here by the merge
from .i18n import tr

_NON_WORD=re.compile(r'[^a-z0-9]+')
_ROMAN_SEQUEL={
    'ii':'2','iii':'3','iv':'4','v':'5','vi':'6','vii':'7','viii':'8','ix':'9','x':'10',
    'xi':'11','xii':'12','xiii':'13','xiv':'14','xv':'15','xvi':'16','xvii':'17','xviii':'18','xix':'19','xx':'20',
}

def normalize_title(value):
    s=latin_lookalikes(value).casefold()   # « Split Fictiоn » (a Cyrillic о) is « Split Fiction »
    s=(s.replace('™','').replace('®','').replace('©',''))
    s=s.replace('++',' plusplus ').replace('+',' plus ')
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode('ascii')
    s=_NON_WORD.sub(' ',s).strip()
    tokens=s.split()
    structural={'part','parts','chapter','chapters','volume','vol','book','episode','season'}
    return ' '.join((_ROMAN_SEQUEL.get(t,t) if t in _ROMAN_SEQUEL and (i==0 or tokens[i-1] not in structural) else t) for i,t in enumerate(tokens))

def _locked(fn):
    """Serialize catalogue mutations and make their final window teardown-safe."""
    @functools.wraps(fn)
    def wrapper(self,*a,**kw):
        # Lock order is always store -> commit. The long catalogue merge already
        # owns store.lock, then enters commit_lock only for its final transaction.
        with self.store.lock:
            lock=getattr(self,'commit_lock',None)
            if lock is None:return fn(self,*a,**kw)
            with lock:
                ev=getattr(self,'cancel_event',None)
                if ev is not None and ev.is_set():
                    raise RuntimeError(tr('Opération catalogue interrompue par arrêt du Catalogue', 'Catalog operation interrupted: the Catalog is shutting down'))
                return fn(self,*a,**kw)
    return wrapper

def stable_catalog_id(identity):
    return 'gd-'+hashlib.sha1(identity.encode('utf-8')).hexdigest()[:16]

def _jcopy(o):
    """Independent copy of JSON data (dict/list/scalars)."""
    t=type(o)
    if t is dict:return {k:_jcopy(v) for k,v in o.items()}
    if t is list:return [_jcopy(v) for v in o]
    return o
