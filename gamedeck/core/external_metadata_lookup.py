import time
from .external_metadata_shared import MIN_SCORE
from .redaction import redact_text
from .metadata_identity import metadata_search_titles
from .i18n import tr


class ExternalMetadataLookupMixin:
    def probe(self):
        if not self.enabled():return {'ok':False,'error':tr('Infos hors Steam désactivées', 'Information from outside Steam disabled')}
        service='igdb' if self.igdb_configured() else 'pcgw';label='IGDB' if service=='igdb' else 'PCGamingWiki'
        try:
            rows=self._igdb_probe_query() if service=='igdb' else self._pcgw_query('Portal 2');self._provider_ok(service);names=[]
            for row in rows or []:
                if not isinstance(row,dict):continue
                name=str(row.get('name') or row.get('page') or '').strip()
                if name:names.append(name)
            if not names:return {'ok':False,'source':service,'stage':'query','configured':True,'error':tr(f'{label} répond mais ne renvoie aucun résultat de test', f'{label} answers but returns no test result')}
            return {'ok':True,'source':service,'stage':'query','configured':True,'count':len(rows or []),'sample':names[0]}
        except Exception as e:
            self._provider_failed(service)
            text=redact_text(e);low=text.casefold();stage='oauth' if ('twitch oauth' in low or 'client id' in low or 'client secret' in low) else 'query'
            return {'ok':False,'source':service,'stage':stage,'configured':True,'error':f'{label}: {text}'}

    # --------------------------------------------------------------------- main
    def _lookup_service(self,service,title,force=False):
        if not self._provider_allowed(service,force):return None
        if not force:
            hit,value=self._cached(service,title)
            if hit:return value
        try:
            if service=='igdb':
                rows=self._igdb_query(title);names=lambda r:[r.get('name')]+[a.get('name') for a in r.get('alternative_names') or [] if isinstance(a,dict)];build=self._igdb_result
            elif service=='pcgw':
                rows=self._pcgw_query(title);names=lambda r:[r.get('page')];build=self._pcgw_result
            else:return None
        except Exception as e:
            self._provider_failed(service)
            if self.logs:self.logs.add('warning',f'métadonnées externes {service} {title}: {redact_text(e)}')
            return None
        self._provider_ok(service);best,best_score,best_pref=None,0.0,-1
        for r in rows:
            if not isinstance(r,dict):continue
            s=max((self.score(title,n) for n in names(r) if n),default=0.0);pref=self._igdb_pc_preference(r) if service=='igdb' else 0
            if s>best_score or (s==best_score and pref>best_pref):best,best_score,best_pref=r,s,pref
        result=build(best,best_score) if best is not None and best_score>=MIN_SCORE else None
        if result and isinstance(result.get('metadata'),dict):
            result['metadata']['match_query']=title;result['metadata']['candidate_count']=len(rows or [])
        if self.logs:
            best_name=''
            if isinstance(best,dict):best_name=str(best.get('name') or best.get('page') or '')
            reason='accepted' if result else ('no_candidates' if not rows else 'low_score')
            self.logs.add('info',f'[metadata:{service}] query={title!r} candidates={len(rows or [])} best={best_name!r} score={best_score:.3f} result={reason}')
        self._remember(service,title,result);return result

    def lookup(self,entry,force=False,bulk=False):
        if not self.enabled():return None
        entry=entry or {};title=str(entry.get('title') or '').strip()
        if not title:return None
        external=entry.get('external_ids') if isinstance(entry.get('external_ids'),dict) else {};igdb_slug=str(external.get('igdb_slug') or '').strip()
        igdb_id=external.get('igdb_id') or entry.get('igdb_id') or (entry.get('enrichment') or {}).get('igdb_id') if isinstance(entry.get('enrichment') or {},dict) else external.get('igdb_id') or entry.get('igdb_id')
        if igdb_id and self.igdb_configured() and self._provider_allowed('igdb',force):
            try:
                rows=self._igdb_id_query(igdb_id)
                if rows:
                    # Numeric IDs from publisher exports must not silently change
                    # the game's *title*. Keep source title and enforce the usual
                    # high-confidence text identity before accepting the payload.
                    best=rows[0]
                    score=self.score(title,best.get('name') or '')
                    if score>=MIN_SCORE:
                        self._provider_ok('igdb')
                        return self._igdb_result(best,score)
            except Exception as ex:
                self._provider_failed('igdb')
                if self.logs:self.logs.add('warning',f'métadonnées IGDB ID {igdb_id}: {redact_text(ex)}')
        if igdb_slug and self.igdb_configured() and self._provider_allowed('igdb',force):
            try:
                rows=self._igdb_slug_query(igdb_slug)
                if rows:self._provider_ok('igdb');return self._igdb_result(rows[0],1.0)
            except Exception as e:
                self._provider_failed('igdb')
                if self.logs:self.logs.add('warning',f'métadonnées IGDB slug {igdb_slug}: {redact_text(e)}')
        aliases=metadata_search_titles(entry,6) or [title]
        alias_limit=1 if bulk else 4
        if self.logs:self.logs.add('info',f'[metadata:identity] title={title!r} aliases={aliases!r}')
        if self.igdb_configured():
            for query in aliases[:alias_limit]:
                result=self._lookup_service('igdb',query,force=force)
                if result:return result
                # Two consecutive provider failures enter backoff. Even an explicit
                # repair (force=True) must not hammer the same invalid OAuth credentials
                # through every alias in the same user action. PCGW fallback still runs.
                if time.monotonic()<float(self._down_until.get('igdb') or 0):
                    if self.logs:self.logs.add('info','IGDB suspendu pour cette recherche après échecs répétés ; repli PCGamingWiki')
                    break
        for query in aliases[:alias_limit]:
            result=self._lookup_service('pcgw',query,force=force)
            if result:return result
        return None
