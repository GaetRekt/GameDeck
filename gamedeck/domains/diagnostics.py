from ..providers.manager_shared import MAX_IMPORT_BYTES
import io
import json
import re
import time
import zipfile
from pathlib import Path
from ..core.redaction import redact_text
from ..core.i18n import tr


class DiagnosticsDomain:
  def _selected_text_file(self,path,max_bytes=65536):
   p=Path(str(path or '')).expanduser()
   # Root backend: only files the Decky user owns (never /etc/shadow & co via an import).
   err=self.user.file_error(p) if getattr(self,'user',None) else ''
   if err:raise ValueError(err)
   if p.is_symlink() or not p.is_file():raise ValueError(tr('Fichier invalide', 'Invalid file'))
   if p.stat().st_size<=0 or p.stat().st_size>max_bytes:raise ValueError(tr('Fichier vide ou trop volumineux', 'Empty or too large file'))
   if getattr(self,'user',None):return self.user.read_text(p,max_bytes=max_bytes,encoding='utf-8',errors='strict')
   from ..core.user_io import safe_read_text
   return safe_read_text(p,max_bytes=max_bytes,encoding='utf-8',errors='strict')

  def import_steamgriddb_key_file(self,path):
   try:
    text=self._selected_text_file(path,16384);value=''
    try:
     doc=json.loads(text);value=str((doc if isinstance(doc,dict) else {}).get('steamgriddb_api_key') or (doc if isinstance(doc,dict) else {}).get('api_key') or (doc if isinstance(doc,dict) else {}).get('key') or '')
    except json.JSONDecodeError:value=text.strip().splitlines()[0] if text.strip() else ''
    value=value.strip()
    if not value or len(value)>512:return {'ok':False,'error':tr('Clé SteamGridDB invalide', 'Invalid SteamGridDB key')}
    r=self.settings.update({'steamgriddb_api_key':value});return {'ok':not bool(r.get('error')),'error':r.get('error','')}
   except Exception as e:return {'ok':False,'error':redact_text(e)}

  def itch_login_file(self,provider_id,path):
   try:
    text=self._selected_text_file(path,16384);value=''
    try:
     doc=json.loads(text);value=str((doc if isinstance(doc,dict) else {}).get('itch_api_key') or (doc if isinstance(doc,dict) else {}).get('api_key') or (doc if isinstance(doc,dict) else {}).get('key') or (doc if isinstance(doc,dict) else {}).get('token') or '')
    except json.JSONDecodeError:value=text.strip().splitlines()[0] if text.strip() else ''
    value=value.strip()
    if not value or len(value)>2048:return {'ok':False,'error':tr('Clé itch.io invalide', 'Invalid itch.io key')}
    return self.providers.itch_login(provider_id,value)
   except Exception as e:return {'ok':False,'error':redact_text(e)}

  def import_sources_path(self,path):
   try:
    text=self._selected_text_file(path,MAX_IMPORT_BYTES)
    return self.providers.import_config(text)
   except Exception as e:return {'ok':False,'error':redact_text(e)}

  @staticmethod
  def _redact_diagnostic(value):
   if isinstance(value,dict):
    return {k:('********' if any(x in str(k).lower() for x in ('password','passwd','passkey','secret','token','api_key','apikey','authkey','public_key','private','cookie','authorization','credential','session_id','sid','magnet','signature')) and v else DiagnosticsDomain._redact_diagnostic(v)) for k,v in value.items()}
   if isinstance(value,list):return [DiagnosticsDomain._redact_diagnostic(v) for v in value]
   if isinstance(value,str):
    value=re.sub(r'(?i)(password|passwd|passkey|token|secret|api[_-]?key|auth[_-]?key|public[_-]?key|credential|session[_-]?id)(\s*[=:]\s*)[^\s,;&#]+',r'\1\2********',value)
    value=re.sub(r'magnet:\?[^\s]+','magnet:?<redacted>',value)
    # https://user:pass@host (qBittorrent/WebDAV/NAS URLs) and bearer/cookie headers.
    value=re.sub(r'(?i)\b([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^/\s@]+@',r'\1********@',value)
    value=re.sub(r'(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=-]{8,}',r'\1 ********',value)
    value=re.sub(r'(?i)(SID|cookie)(\s*[=:]\s*)[^\s,;]+',r'\1\2********',value)
    # Tracker/API query credentials and local usernames are not useful in a support bundle.
    value=re.sub(r'(?i)([?&](?:passkey|token|api[_-]?key|auth[_-]?key|sid|session[_-]?id|signature|sig|x-amz-signature|x-amz-security-token)=)[^&#\s]+',r'\1********',value)
    value=re.sub(r'(?<![A-Za-z0-9_.-])(/home/)[^/\s]+',r'\1<user>',value)
    value=re.sub(r'(?<![A-Za-z0-9_.-])(/run/media/)[^/\s]+',r'\1<user>',value)
   return value

  @staticmethod
  def _redact_shared_data(value):
   """Support-export-only: retain HTTPS origin, NEVER any download path/query.

   This is deliberately stricter than the persisted download state, whose real
   URLs must remain available for resume/retry. Keep the runtime state intact.
   """
   from urllib.parse import urlsplit
   def hide(match):
    raw=match.group(0)
    try:
     parts=urlsplit(raw)
     if parts.scheme.lower() not in ('http','https') or not parts.hostname:return '[URL expurgée]'
     host=parts.hostname
     if ':' in host and not host.startswith('['):host='['+host+']'
     # Avoid exposing userinfo, signed paths, query parameters and fragments.
     port=parts.port
     return parts.scheme.lower()+'://'+host+((':'+str(port)) if port else '')+'/[chemin masqué]'
    except (ValueError,TypeError):return '[URL expurgée]'
   if isinstance(value,dict):
    return {key:DiagnosticsDomain._redact_shared_data(item) for key,item in value.items()}
   if isinstance(value,(tuple,list)):
    return [DiagnosticsDomain._redact_shared_data(item) for item in value]
   if isinstance(value,str):
    # The first pass masks credentials and magnet URIs; this pass also hides
    # opaque path identifiers which might be usable as temporary access links.
    return re.sub(r'''https?://[^\s<>"'`|)\]]+''',hide,value,flags=re.I)
   return value

  def _launcher_rows(self):
   """Catalogue games installed through GameDeck and the Steam launcher they really run."""
   from ..core.diagnostic_report import STUB_MARKER
   rows=[];seen=set()
   for game in (self.library.list() or []):
    cid=game.get('catalog_id')
    if not cid:continue
    try:entry=self.catalog.get(cid) or {'id':cid,'title':game.get('title')}
    except Exception:entry={'id':cid,'title':game.get('title')}
    path=self.steam.catalog_launcher_path(entry);seen.add(path.name)
    try:text=path.read_text(encoding='utf-8',errors='replace')[:65536] if path.is_file() else ''
    except OSError:text=''
    exe=str(game.get('executable') or '')
    rows.append({'catalog_id':cid,'title':entry.get('title') or game.get('title'),'installed':bool(entry.get('installed')),'exists':path.is_file(),
                 'stub':STUB_MARKER in text,'executable':exe,'executable_exists':bool(exe) and Path(exe).exists()})
   try:extra=sorted(p for p in self.steam.launcher_dir.glob('catalog-*.sh') if p.name not in seen)[:200]
   except OSError:extra=[]
   for p in extra:
    try:text=p.read_text(encoding='utf-8',errors='replace')[:65536]
    except OSError:continue
    if STUB_MARKER not in text:rows.append({'catalog_id':p.stem,'title':p.stem,'installed':False,'exists':True,'stub':False})
   return rows

  def _catalog_inventory_rows(self):
   # The share flow built this inventory twice (RAPPORT_DIAGNOSTIC summary + JSONL) over
   # the whole catalogue; one snapshot is reused for a few seconds.
   cached=getattr(self,'_inventory_rows_cache',None)
   if cached and time.monotonic()-cached[0]<15:return cached[1]
   rows=self._build_catalog_inventory_rows();self._inventory_rows_cache=(time.monotonic(),rows)
   return rows

  def _build_catalog_inventory_rows(self):
   from ..core.catalog_scan import visit_catalog_rows
   rows=[]
   def accept(e):
    sources=[x for x in (e.get('sources') or []) if isinstance(x,dict)]
    art=dict(e.get('artwork') or {});en=dict(e.get('enrichment') or {});ext=dict(e.get('external_ids') or {})
    nested=en.get('metadata') if isinstance(en.get('metadata'),dict) else {}
    def has_fact(*names):
     return any(bool(obj.get(name)) for obj in (e,en,nested) for name in names)
    providers=sorted({str(x.get('provider') or '') for x in sources if x.get('provider')})
    kinds=sorted({str(x.get('kind') or '') for x in sources if x.get('kind')})
    rows.append({'id':e.get('id'),'title':e.get('title'),'installed':bool(e.get('installed')),'installed_game_id':e.get('installed_game_id'),
                 'store_appid':int(e.get('store_appid') or 0),'steam_appid':int(e.get('steam_appid') or 0),'sgdb_game_id':e.get('sgdb_game_id'),'igdb_id':e.get('igdb_id') or en.get('igdb_id') or ext.get('igdb_id'),
                 'identity_unreliable':bool(e.get('identity_unreliable')),'stale':bool(e.get('stale')),'adopted_shortcut':bool(e.get('adopted_shortcut')),
                 'source_count':len(sources),'providers':providers,'kinds':kinds,'version':e.get('version'),'installed_version':e.get('installed_version'),
                 'metadata_source':en.get('metadata_source'),'match_method':en.get('match_method'),'match_score':en.get('match_score') or en.get('external_match_score') or 0,'match_query':en.get('match_query'),'matched_name':en.get('matched_name'),
                 'title_origin':e.get('title_origin'),'title_match_score':e.get('title_match_score') or 0,'identity_class':e.get('identity_class'),'identity_confidence':e.get('identity_confidence'),
                 'artwork':{k:bool(art.get(k)) for k in ('cover','header','hero','logo')},'has_enrichment':bool(e.get('enrichment')),
                 'has_genres':has_fact('genres','genre'),'has_description':has_fact('description','summary','storyline'),'has_platforms':has_fact('platforms','platform')})
   visit_catalog_rows(self.catalog,accept,False)
   return rows

  @staticmethod
  def _catalog_inventory_summary(rows):
   from collections import Counter
   providers=Counter();kinds=Counter()
   for r in rows:
    providers.update(r.get('providers') or []);kinds.update(r.get('kinds') or [])
   total=len(rows)
   return {'count':total,'installed':sum(bool(r.get('installed')) for r in rows),'store_appid':sum(bool(r.get('store_appid')) for r in rows),
           'steam_appid':sum(bool(r.get('steam_appid')) for r in rows),'identity_unreliable':sum(bool(r.get('identity_unreliable')) for r in rows),
           'stale':sum(bool(r.get('stale')) for r in rows),'adopted_shortcut':sum(bool(r.get('adopted_shortcut')) for r in rows),
           'no_artwork':sum(not any((r.get('artwork') or {}).values()) for r in rows),'partial_artwork':sum(any((r.get('artwork') or {}).values()) and not all((r.get('artwork') or {}).get(k) for k in ('cover','header','hero')) for r in rows),'complete_artwork':sum(all((r.get('artwork') or {}).get(k) for k in ('cover','header','hero')) for r in rows),
           'enriched':sum(bool(r.get('has_enrichment')) for r in rows),
           'with_genres':sum(bool(r.get('has_genres')) for r in rows),'with_description':sum(bool(r.get('has_description')) for r in rows),
           'with_platforms':sum(bool(r.get('has_platforms')) for r in rows),
           'with_store_facts':sum(bool(r.get('has_genres') and r.get('has_description') and (r.get('artwork') or {}).get('cover')) for r in rows),
           'providers':dict(providers.most_common(20)),'kinds':dict(kinds.most_common(20))}

  @staticmethod
  def _catalog_identity_duplicates(rows):
   groups={}
   for r in rows:
    key=' '.join(str(r.get('title') or '').casefold().split())
    if key:groups.setdefault(key,[]).append(r)
   return [{'title_key':k,'count':len(v),'games':v} for k,v in groups.items() if len(v)>1]

  def _diagnostic_report_data(self,frontend=None):
   import shutil
   from ..core.diagnostic_report import TOOLS
   from ..core.secure_fetch import ca_bundle
   def safe(fn,default):
    try:return fn()
    except Exception as e:self.logs.add('error',f'diagnostic: {e}');return default
   fe=frontend if isinstance(frontend,dict) else {}
   if len(json.dumps(fe,default=str))>262144:fe={**fe,'events':(fe.get('events') or [])[-50:],'truncated':True}
   pipe=self.torrent_pipeline;trace=getattr(pipe,'install_trace_for',None)
   # per-job install traces live in install-traces/<job>.jsonl; attach the last 30 steps.
   transfers=safe(lambda:[{**r,'install_trace':trace(r.get('id'),30,r)} if callable(trace) else r for r in (pipe.list(False) or [])],[])+safe(lambda:[{**d,'type':d.get('type') or 'http'} for d in (self.downloads.list() or [])[-30:]],[])
   deps=safe(lambda:(self.dependency_status() or {}).get('items') or [],[])
   tools={t:bool(shutil.which(t)) for t in TOOLS}
   # The backend PATH does not include GameDeck-managed binaries. Report effective
   # capability, not only system PATH presence, otherwise managed aria2/qBittorrent
   # are incorrectly shown as absent in RAPPORT_DIAGNOSTIC.md.
   dep_by_id={str(d.get('id') or ''):d for d in deps if isinstance(d,dict)}
   if (dep_by_id.get('aria2c') or {}).get('available'):tools['aria2c']=True
   if (dep_by_id.get('qbittorrent') or {}).get('available'):tools['qbittorrent-nox']=True
   cert=safe(lambda:self.certification.get(),{'ok':True,'exists':False,'run':None}) if hasattr(self,'certification') else {'ok':True,'exists':False,'run':None}
   if cert.get('exists'):
    cert['events']=safe(lambda:self.certification.events(cert.get('run_id') or '',120),[])
   inventory=safe(self._catalog_inventory_rows,[])
   return {'version':self.VERSION,'now':time.time(),'os':getattr(self,'platform_info',{}),'ca_bundle':ca_bundle(),
           'tools':tools,'transfers':transfers,'launchers':safe(self._launcher_rows,[]),'launch_events':safe(lambda:self.steam.launch_diagnostics(160),[]),
           'catalog_inventory':self._catalog_inventory_summary(inventory),'catalog_jobs':safe(self.catalog_jobs,{}),
           'gsh_media':safe(self.gsh_media.status,{}) if getattr(self,'gsh_media',None) else {},
           # Which GameSourceHub root/route answered Discovery, or who refused it (enums only).
           'gsh_discovery':safe(__import__('gamedeck.core.gsh_discovery',fromlist=['x']).discovery_route_status,{}),
           'dependencies':deps,'runtime_health':safe(self.runtime_health.snapshot,{}),'certification':cert,'settings':safe(self.settings.public,{}),
           'logs':self.logs.list(),'important_logs':safe(lambda:self.logs.important(240),[]),'frontend':fe}

  def diagnostic_report(self,frontend=None):
   """(markdown, redacted data) — RAPPORT_DIAGNOSTIC.md, to share when asking for help."""
   from ..core.diagnostic_report import render
   data=self._redact_shared_data(self._redact_diagnostic(self._diagnostic_report_data(frontend)))
   return self._redact_shared_data(self._redact_diagnostic(render(data))),data

  def _diagnostic_document(self):
   from ..core.gsh_api_diagnostics import snapshot as api_snapshot
   cert=self.certification.get() if hasattr(self,'certification') else {'ok':True,'exists':False,'run':None}
   if cert.get('exists') and hasattr(self,'certification'):
    cert={**cert,'events':self.certification.events(cert.get('run_id') or '',160)}
   doc={'version':self.VERSION,'generated_at':int(time.time()),'status':self.status(),'controller':self.controller_state(),'operations':self.operation_center(),'catalog_jobs':self.catalog_jobs(),'dependencies':self.dependency_status(),'settings':self.settings.public(),'certification':cert,'logs':self.logs.list()[-200:],'important_logs':self.logs.important(240)}
   doc['gsh_api']=api_snapshot()
   return self._redact_shared_data(self._redact_diagnostic(doc))

  def export_controller_diagnostic(self,frontend=None):
   root=self.home/'Games/GameDeck/diagnostics';self.user.ensure_dir(root)
   stamp=int(time.time());path=root/f"controller-{stamp}.json"
   doc=self._diagnostic_document();self.user.write_text(path,json.dumps(doc,ensure_ascii=False,indent=2,default=str),0o600)
   report,_data=self.diagnostic_report(frontend);md=root/f"RAPPORT_DIAGNOSTIC-{stamp}.md";self.user.write_text(md,report,0o600)
   inv=root/f"CATALOG-INVENTORY-{stamp}.jsonl";inv_rows=self._redact_shared_data(self._redact_diagnostic(self._catalog_inventory_rows()));self.user.write_text(inv,'\n'.join(json.dumps(x,ensure_ascii=False,default=str) for x in inv_rows)+'\n',0o600)
   dup=root/f"IDENTITY-DUPLICATES-{stamp}.jsonl";dups=self._redact_shared_data(self._redact_diagnostic(self._catalog_identity_duplicates(inv_rows)));self.user.write_text(dup,'\n'.join(json.dumps(x,ensure_ascii=False,default=str) for x in dups)+'\n',0o600)
   imp=root/f"IMPORTANT-EVENTS-{stamp}.jsonl";self.user.write_text(imp,'\n'.join(json.dumps(x,ensure_ascii=False,default=str) for x in doc.get('important_logs') or [])+'\n',0o600)
   out={'ok':True,'path':str(path),'report':str(md),'catalog_inventory':str(inv),'identity_duplicates':str(dup),'important_events':str(imp)}
   if hasattr(self,'certification'):
    cert=self.certification.get()
    if cert.get('exists'):
     cjson=root/f"CERTIFICATION-{stamp}.json";cmd=root/f"CERTIFICATION-{stamp}.md";cevents=root/f"CERTIFICATION-EVENTS-{stamp}.jsonl"
     self.user.write_text(cjson,json.dumps(self._redact_shared_data(self._redact_diagnostic({**cert,'events':self.certification.events(cert.get('run_id') or '',500)})),ensure_ascii=False,indent=2,default=str),0o600)
     self.user.write_text(cmd,self._redact_shared_data(self._redact_diagnostic(self.certification.render_markdown(cert.get('run_id') or ''))),0o600)
     lines='\n'.join(json.dumps(self._redact_shared_data(self._redact_diagnostic(x)),ensure_ascii=False,default=str) for x in self.certification.events(cert.get('run_id') or '',500))+'\n'
     self.user.write_text(cevents,lines,0o600)
     snap_dir=root/f"CERTIFICATION-SNAPSHOTS-{stamp}";snap_paths=[]
     for item in self.certification.snapshots(cert.get('run_id') or '',48):
      self.user.ensure_dir(snap_dir);sp=snap_dir/str(item.get('name') or 'snapshot.json')
      self.user.write_text(sp,json.dumps(self._redact_shared_data(self._redact_diagnostic(item.get('data') or {})),ensure_ascii=False,indent=2,default=str),0o600);snap_paths.append(str(sp))
     out.update({'certification':str(cjson),'certification_report':str(cmd),'certification_events':str(cevents),'certification_snapshots':snap_paths})
   return out

  def diagnostic_share_start(self,frontend=None):
   """Expose a redacted diagnostic ZIP to the phone through the one-shot LAN server."""
   doc=self._diagnostic_document();stamp=time.strftime('%Y%m%d-%H%M%S')
   report,data=self.diagnostic_report(frontend);doc['diagnostic_report_data']={k:data.get(k) for k in ('tools','ca_bundle','transfers','launchers','catalog_inventory','catalog_jobs','gsh_media','gsh_discovery','runtime_health','frontend')}
   raw=json.dumps(doc,ensure_ascii=False,indent=2,default=str).encode('utf-8','backslashreplace')
   log_lines=[]
   for row in doc.get('logs') or []:
    if isinstance(row,dict):log_lines.append(f"{row.get('ts') or row.get('time') or ''} {row.get('level') or ''} {row.get('message') or row.get('msg') or ''}".strip())
    else:log_lines.append(str(row))
   buf=io.BytesIO()
   with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zf:
    zf.writestr('RAPPORT_DIAGNOSTIC.md',report.encode('utf-8','backslashreplace'))
    zf.writestr('diagnostic.json',raw)
    zf.writestr('logs.txt',('\n'.join(log_lines)+'\n').encode('utf-8','backslashreplace'))
    zf.writestr('important-events.jsonl',('\n'.join(json.dumps(x,ensure_ascii=False,default=str) for x in (doc.get('important_logs') or []))+'\n').encode('utf-8','backslashreplace'))
    inv_rows=self._redact_shared_data(self._redact_diagnostic(self._catalog_inventory_rows() if hasattr(self,'catalog') else []))
    zf.writestr('catalog-inventory.jsonl',('\n'.join(json.dumps(x,ensure_ascii=False,default=str) for x in inv_rows)+'\n').encode('utf-8','backslashreplace'))
    duplicates=self._redact_shared_data(self._redact_diagnostic(self._catalog_identity_duplicates(inv_rows)));zf.writestr('identity-duplicates.jsonl',('\n'.join(json.dumps(x,ensure_ascii=False,default=str) for x in duplicates)+'\n').encode('utf-8','backslashreplace'))
    if hasattr(self,'certification'):
     cert=self.certification.get()
     if cert.get('exists'):
      events=self.certification.events(cert.get('run_id') or '',500)
      zf.writestr('CERTIFICATION.json',json.dumps(self._redact_shared_data(self._redact_diagnostic({**cert,'events':events})),ensure_ascii=False,indent=2,default=str).encode('utf-8','backslashreplace'))
      zf.writestr('CERTIFICATION.md',str(self._redact_shared_data(self._redact_diagnostic(self.certification.render_markdown(cert.get('run_id') or '')))).encode('utf-8','backslashreplace'))
      zf.writestr('certification-events.jsonl',('\n'.join(json.dumps(self._redact_shared_data(self._redact_diagnostic(x)),ensure_ascii=False,default=str) for x in events)+'\n').encode('utf-8','backslashreplace'))
      snapshots=self.certification.snapshots(cert.get('run_id') or '',48)
      index=[]
      for item in snapshots:
       name=str(item.get('name') or 'snapshot.json');index.append(name)
       zf.writestr('certification-snapshots/'+name,json.dumps(self._redact_shared_data(self._redact_diagnostic(item.get('data') or {})),ensure_ascii=False,indent=2,default=str).encode('utf-8','backslashreplace'))
      if index:zf.writestr('certification-snapshots/INDEX.json',json.dumps({'files':index},ensure_ascii=False,indent=2).encode('utf-8','backslashreplace'))
    zf.writestr('README.txt',('Diagnostic GameDeck expurgé automatiquement des secrets.\n'
                               'Pour un signalement : joindre RAPPORT_DIAGNOSTIC.md (et diagnostic.json si demandé), avec le numéro de version.\n'
                               'catalog-inventory.jsonl contient le listing complet et les preuves de binding ; identity-duplicates.jsonl groupe les titres identiques.\n'
                               'important-events.jsonl conserve warnings/erreurs/installations même quand les logs metadata récents sont verbeux.\n'
                               'CERTIFICATION.* contient la campagne de certification et les validations utilisateur si une campagne est active.\n'
                               'certification-snapshots/ contient l’état exact capturé au moment de chaque ✕ Problème.\n'
                               'Le lien de partage est temporaire et accessible uniquement sur le réseau local.\n').encode('utf-8'))
   # Like pairing_start, a missing LAN address (or any server error) is a structured
   # error the QR dialog can display, never an exception through Decky's RPC bridge.
   try:return self.pairing.start_share('Diagnostic GameDeck',f'GameDeck-diagnostic-{stamp}.zip',buf.getvalue(),ttl=300)
   except Exception as e:return {'ok':False,'error':redact_text(e)}

