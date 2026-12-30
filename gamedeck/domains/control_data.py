import json
from pathlib import Path
from ..core.redaction import redact_text
from ..core.i18n import tr, shown_rows


class ControlDataDomain:

  def registry_configure_file(self,path):
   p=Path(str(path or '')).expanduser()
   try:
    if getattr(self,'user',None):raw=self.user.read_text(p,max_bytes=65536,encoding='utf-8')
    else:
     from ..core.user_io import safe_read_text
     raw=safe_read_text(p,max_bytes=65536,encoding='utf-8')
    doc=json.loads(raw)
   except Exception as e:return {'ok':False,'error':'Configuration registre illisible : '+redact_text(e)}
   if not isinstance(doc,dict):return {'ok':False,'error':tr('Configuration registre : objet JSON requis', 'Registry setup: JSON object required')}
   return self.registry_configure(str(doc.get('url') or ''),str(doc.get('key_id') or ''),str(doc.get('public_key') or doc.get('key') or ''),bool(doc.get('enabled',True)))

  def get_history(self,limit=200,event='',status='',catalog_id=''):
   items=list(self.history.list(limit=max(int(limit or 200),200),event=event,status=status,catalog_id=catalog_id))
   if not event or event in {'download','torrent'}:
    for d in self.downloads.list():
     if d.get('trial') is True or event and event!='download':continue
     st=str(d.get('status') or '')
     if status and st!=status:continue
     items.append({'id':'download:'+str(d.get('id')),'ts':int(d.get('created_at') or 0),'event':'download','status':st,'catalog_id':d.get('catalog_id') or '','game_id':'','title':d.get('title') or d.get('id'),'detail':d.get('error') or f"{d.get('type') or 'download'} · {d.get('progress') or 0}%",'provider':'','meta':{'progress':d.get('progress'),'target':d.get('target')}})
    for j in self.torrent_pipeline.list(True):
     if j.get('trial') is True or event and event!='torrent':continue
     st=str(j.get('status') or '')
     if status and st!=status:continue
     if catalog_id and str(j.get('catalog_id') or '')!=str(catalog_id):continue
     typ='direct' if j.get('type')=='direct' else 'torrent'
     items.append({'id':typ+':'+str(j.get('id')),'ts':int(j.get('created_at') or 0),'event':'torrent','status':st,'catalog_id':j.get('catalog_id') or '','game_id':j.get('installed_game_id') or '','title':j.get('title') or j.get('id'),'detail':j.get('error') or f"{typ} · {j.get('progress') or 0}%",'provider':j.get('provider') or '','meta':{'progress':j.get('progress'),'save_path':j.get('save_path'),'type':typ}})
   items.sort(key=lambda x:int(x.get('ts') or 0),reverse=True)
   return {'ok':True,'items':shown_rows(items[:max(1,min(1000,int(limit or 200)))]),'stats':self.history.stats()}  # Shown in the screen's language

  def clear_history(self):
   events=self.history.clear();downloads=self.downloads.clear_finished();torrents=self.torrent_pipeline.clear_finished_jobs()
   return {'ok':True,'events':events.get('removed',0) if isinstance(events,dict) else 0,'downloads':downloads,'torrents':torrents}

  def query_library(self,query='',filters=None,sort='title',descending=False,limit=500):
   return self.library_manager.query(query,filters,sort,descending,limit)

  def query_library_page(self,query='',filters=None,sort='title',descending=False,offset=0,limit=80):
   return self.library_manager.query(query,filters,sort,descending,limit,offset,True)

  def set_library_pref(self,catalog_id,patch):return self.library_manager.set_pref(catalog_id,patch)

  def dependency_status(self):return self.dependencies.status()

  def dependency_jobs(self):return self.dependencies.jobs()

  def _dependency_event(self,event,dep_id,r,success_detail):
   queued=bool(r.get('started'))
   self.history.add(event,status='queued' if queued else ('ok' if r.get('ok') else 'error'),title=str(dep_id),detail=r.get('error') or ('Opération lancée en arrière-plan' if queued else success_detail))
   return r

  def dependency_install(self,dep_id):
   return self._dependency_event('dependency',dep_id,self.dependencies.start(dep_id,'install'),'Installation/activation terminée')

  def dependency_update(self,dep_id):
   return self._dependency_event('dependency-update',dep_id,self.dependencies.start(dep_id,'update'),'Mise à jour terminée')

  def dependency_repair(self,dep_id):
   return self._dependency_event('dependency-repair',dep_id,self.dependencies.start(dep_id,'repair'),'Réparation terminée')

  def registry_status(self):return self.provider_registry.status()

  def registry_configure(self,url,key_id,public_key,enabled=True):return self.provider_registry.configure(url,key_id,public_key,enabled)

  def registry_list(self):return self.provider_registry.fetch()

  def registry_install(self,provider_id):
   r=self.provider_registry.install(provider_id);self.history.add('provider-install',status='ok' if r.get('ok') else 'error',title=str(provider_id),detail=r.get('error') or 'Provider installé');return r

  def registry_uninstall(self,provider_id):
   r=self.provider_registry.uninstall(provider_id);self.history.add('provider-uninstall',status='ok' if r.get('ok') else 'error',title=str(provider_id),detail=r.get('error') or 'Provider retiré');return r

  def registry_rollback(self,provider_id):
   r=self.provider_registry.rollback(provider_id);self.history.add('provider-rollback',status='ok' if r.get('ok') else 'error',title=str(provider_id),detail=r.get('error') or 'Provider restauré');return r

