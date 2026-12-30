"""Persist only safe direct state; rebind a private resolution without discarding staging."""
import hashlib
import time
import uuid
from .steam import clean_title
from .torrent_direct_state import persistent_direct_parts
from .source_identity import same_identity
from .i18n import tr


def rehydrate(self,item,normalized):
    for job in self.store.load() or []:
        if job.get('type')!='direct' or job.get('status')!='error' or not job.get('direct_resume_requires_source'):continue
        if not item.get('release_id') or job.get('release_id')!=item['release_id']:continue
        if any(str(job.get(j) or '')!=str(item.get(i) or '') for j,i in [('source_id','id'),('catalog_id','catalog_id'),('version','version'),('provider','provider'),('install_root','install_root'),('update_target_game_id','update_target_game_id')]):continue
        if (job.get('source_identity') is not None or item.get('source_identity') is not None) and not same_identity(job.get('source_identity'),item.get('source_identity')):continue
        old=job.get('direct_parts') or []
        if len(old)!=len(normalized) or any(a.get('filename')!=b.get('filename') or a.get('checksum')!=b.get('checksum') for a,b in zip(old,normalized)):continue
        persisted,requires_source=persistent_direct_parts(normalized)
        self._direct_runtime_parts[job['id']]=normalized
        patched=self._patch(job['id'],status='queued',state='queued',error=None,current_download_id='',direct_parts=persisted,direct_resume_requires_source=requires_source)
        self._start_direct_worker(job['id'])
        return {'ok':True,'queued':True,'resumed':True,'direct':True,'torrent_job':patched,'job_id':job['id']}
    return None


def reserve_direct_job(self,item,normalized):
    resumed=rehydrate(self,item,normalized)
    if resumed:return resumed
    jid=str(uuid.uuid4());save=self.root/jid;self._ensure_dir(save)
    uri_id='direct:sha256:'+hashlib.sha256('\n'.join('\n'.join([x['url'],*(x.get('mirrors') or [])]) for x in normalized).encode('utf-8','ignore')).hexdigest()
    persisted_parts,resume_requires_source=persistent_direct_parts(normalized)
    self._direct_runtime_parts[jid]=normalized
    job={'id':jid,'title':clean_title(item.get('title') or item.get('id') or tr('Téléchargement direct', 'Direct download')),
         'display_title':item.get('display_title'),'provider':item.get('provider'),'source_id':item.get('id'),'catalog_id':item.get('catalog_id'),
         'catalog_provider':item.get('catalog_provider'),'catalog_source_id':item.get('catalog_source_id'),
         'auto_install_requested':item.get('auto_install_requested') is True,'version':item.get('version'),'artwork':item.get('artwork'),'description':item.get('description'),'origin_source':item.get('origin_source') or item.get('source_name'),'coop':item.get('coop'),'multiplayer':item.get('multiplayer'),
         'status':'queued','progress':0,'type':'direct','uri':uri_id,
         'transport':'http-multipart' if len(normalized)>1 else 'http-archive','tag':'','hash':'',
         'save_path':str(save),'content_path':'','name':'','dlspeed':0,'eta':0,'state':'queued',
         'created_at':int(time.time()),'last_progress_at':int(time.time()),'last_seen_at':int(time.time()),
         **{k:item[k] for k in ('release_id','canonical_game_id','installer_hints','release_installer_hints','source_identity','content_kind','catalog_variant_id','automatic_update','trial') if item.get(k)},
         'recipe':self._recipe(item),'part_files':[],'direct_parts':persisted_parts,'direct_resume_requires_source':resume_requires_source,'direct_completed':{},'current_download_id':'',
         'update_mode':bool(item.get('update_mode')),'update_target_game_id':item.get('update_target_game_id'),
         'update_target_dir':item.get('update_target_dir'),'update_from_version':item.get('update_from_version'),
         'adopted_external_update':bool(item.get('adopted_external_update')),'repair_mode':bool(item.get('repair_mode')),
         'install_root':str(item.get('install_root') or ''),
         'operation':'repair' if item.get('repair_mode') else ('update' if item.get('update_mode') else 'install')}
    try:
        cb=getattr(self,'certification_run_id_cb',None);rid=str(cb() or '') if callable(cb) else ''
        if rid:job['cert_run_id']=rid[:120]
    except Exception:pass
    self.store.mutate(lambda rows:rows.append(job))
    self._start_direct_worker(jid)
    return {'ok':True,'queued':True,'torrent_job':job,'job_id':jid,'direct':True,'parts':len(normalized)}
