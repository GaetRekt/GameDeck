import time

from .catalog_apart import apart
from .catalog_perf import catalog_worker_guard
from .catalog_common import _locked
from .catalog_runtime_cache import CatalogRuntimeCacheMixin
from .catalog_runtime_state import CatalogRuntimeStateMixin
from .catalog_sqlite import MISS
from .i18n import tr


class CatalogRuntimeMixin(CatalogRuntimeCacheMixin, CatalogRuntimeStateMixin):
    @apart(progress='progress_cb')
    @_locked
    def cleanup_stale(self,max_age_days=30,force=False,progress_cb=None):
        """Remove only proven catalogue residue; never delete installed game files.

        A stale row is eligible only when it is not installed/adopted.  By default it must
        have been stale for ``max_age_days``.  Steam shortcut ids are returned to the
        frontend, which independently verifies GameDeck ownership before removing them.
        """
        try:days=max(0,int(max_age_days))
        except (TypeError,ValueError):days=30
        force=bool(force);now=int(time.time());cutoff=now-days*86400
        def emit(phase,current,progress,done=0,total=0,detail=''):
            if not progress_cb:return
            try:progress_cb(phase=phase,current=current,progress=progress,done=done,total=total,detail=detail,error='')
            except Exception:pass
        emit('load',tr('Lecture du catalogue', 'Reading the catalog'),2)
        try:
            with catalog_worker_guard():
                # Drop the parsed UI/search cache *before* reparsing catalog.json.
                # A 30-100+ MB JSON expands to several times that size as Python objects;
                # keeping the old parsed tree while loading a second one can trigger an
                # OOM-kill (which Python cannot catch as MemoryError). The cache is
                # read-only/derivable and will rebuild lazily after cleanup.
                self.drop_read_cache()
                d=self._doc();kept=[];removed=[];steam_ids=set();kept_recent=0
                games=d.get('games',[]) or [];total=len(games);step=max(1,total//120) if total else 1
                emit('scan',tr(f'Analyse 0/{total}', f'Analysing 0/{total}'),6,0,total)
                for idx,g in enumerate(games,1):
                    if idx==1 or idx==total or idx%step==0:
                        emit('scan',tr(f'Analyse {idx}/{total}', f'Analysing {idx}/{total}'),6+int(64*idx/max(1,total)),idx,total,str(g.get('title') or g.get('id') or '')[:120])
                    eligible=bool(g.get('stale')) and not bool(g.get('installed')) and not bool(g.get('adopted_shortcut'))
                    if eligible:
                        stamp=int(g.get('stale_since') or g.get('updated_at') or g.get('created_at') or now)
                        eligible=force or stamp<=cutoff
                        if not eligible:kept_recent+=1
                    if not eligible:
                        kept.append(g);continue
                    removed.append({'id':g.get('id'),'title':g.get('title'),'stale_since':g.get('stale_since')})
                    for value in [g.get('steam_appid'),*(g.get('retired_steam_appids') or [])]:
                        try:n=int(value or 0)
                        except (TypeError,ValueError):n=0
                        if n>=0x80000000:steam_ids.add(n)
                if removed:
                    emit('commit',tr('Écriture transactionnelle du catalogue', 'Writing the catalog (transaction)'),72,total,total,tr(f'{len(removed)} entrée(s) à retirer', f'{len(removed)} entry(ies) to remove'))
                    d['games']=kept;d['cleaned_at']=now;self.store.save(d)
                else:
                    emit('commit',tr('Aucune entrée obsolète à retirer', 'No obsolete entry to remove'),72,total,total)
                # Internal-only list lets CatalogDomain sweep generated placeholder files
                # without reparsing the 30-100+ MB catalogue a second time.
                remaining_ids=[str(g.get('id') or '') for g in kept if str(g.get('id') or '')]
        except MemoryError:
            emit('error',tr('Mémoire insuffisante', 'Not enough memory'),0)
            return {'ok':False,'error':tr('Mémoire insuffisante pendant le nettoyage ; catalogue inchangé', 'Not enough memory during the cleanup; catalog unchanged'),'removed':0}
        emit('catalog-done',tr('Catalogue analysé', 'Catalog analysed'),75,len(removed),max(1,len(removed)),tr(f'{len(removed)} entrée(s) obsolète(s)', f'{len(removed)} obsolete entry(ies)'))
        return {'ok':True,'removed':len(removed),'items':removed[:100],'cleanup_ids':[str(x.get('id') or '') for x in removed if x.get('id')],'kept_recent':kept_recent,'days':days,'force':force,'steam_appids':sorted(steam_ids),'files_deleted':0,'_remaining_ids':remaining_ids}

    def info(self):
        # Status is polled frequently by Gaming Mode. Reuse the parsed catalogue
        # while catalog.json is unchanged instead of reparsing a large Hydra feed.
        hit=self.index_info()                                # Counters stored in the index
        if hit is not MISS:return hit
        c=self._read_cache();games=c['rows']
        eligible=lambda g: (not g.get('stale') or g.get('installed') or g.get('adopted_shortcut')) and (not g.get('identity_unreliable') or g.get('installed') or g.get('adopted_shortcut'))
        def mapped_shortcut(g):
            try:return int(g.get('steam_appid') or 0)>=0x80000000
            except (TypeError,ValueError):return False
        return {'schema':c.get('schema'),'source_model_revision':int(c.get('source_model_revision') or 0),'synced_at':c.get('synced_at',0),'providers':c.get('provider_health',{}),'count':len(games),'installed':sum(1 for g in games if g.get('installed')),'install_present':sum(1 for g in games if g.get('install_present') is True),'install_missing':sum(1 for g in games if g.get('installed') and g.get('install_present') is False),'adopted':sum(1 for g in games if g.get('adopted_shortcut') or g.get('adopted_external')),'steam_native_linked':sum(1 for g in games if g.get('steam_native_link')),'steam_eligible':sum(1 for g in games if eligible(g)),'steam_mapped_shortcuts':sum(1 for g in games if mapped_shortcut(g)),'excluded_steam':sum(1 for g in games if not eligible(g)),'stale':sum(1 for g in games if g.get('stale'))}
