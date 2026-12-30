import asyncio
import re
from ..core.redaction import redact_text
from ..core.catalog_scan import visit_catalog_rows
from ..core.i18n import tr


def _catalog_facts(app):
 """Retain installed rows only; scan without materializing the full catalogue."""
 installed=[];need_7zip=False
 def accept(ce):
  nonlocal need_7zip
  if ce.get('installed'):installed.append(ce)
  if need_7zip:return
  for src in ce.get('sources') or []:
   tr=str(src.get('transport') or '').casefold();fn=str(src.get('filename_hint') or src.get('filename') or '').casefold()
   if tr=='http-multipart' or fn.endswith(('.rar','.7z','.zip.001','.7z.001')) or re.search(r'\.part0*1\.rar$',fn):
    need_7zip=True;break
 visit_catalog_rows(app.catalog,accept)
 return installed,need_7zip


def _host_facts(app,installed):
 described=app.providers.describe();dep=app.dependencies.status()
 installed_games=[app.library.get(e.get('installed_game_id')) for e in installed if e.get('installed_game_id')]
 return described,dep,installed_games,list(app.move_manager.journal.load()),app.provider_registry.status()


def _stage(app,name,done=0,total=0):
 app._target_smoke_progress={'stage':name,'done':done,'total':total}

async def run_target_smoke(app):
 _stage(app,'system')
 base=await asyncio.to_thread(app.target_smoke.run_sync)
 checks=list(base.get('checks') or [])
 _stage(app,"catalog")
 installed,need_7zip=await asyncio.to_thread(_catalog_facts,app)
 verified=0
 unhealthy=[]
 for index,e in enumerate(installed):
  _stage(app,"installed",index,len(installed))
  cid=e.get('id')
  if not cid:continue
  try:v=await app.verify_catalog(cid)
  except Exception as exc:
   unhealthy.append({'catalog_id':cid,'title':e.get('title') or cid,'error':redact_text(exc)});continue
  verified+=1
  if not v.get('ok'):
   bad=[c.get('label') or c.get('id') for c in (v.get('checks') or []) if not c.get('ok')]
   unhealthy.append({'catalog_id':cid,'title':e.get('title') or cid,'failed_checks':bad})
 checks.append(app.target_smoke._check('installed-verify',tr('Vérification des jeux installés', 'Check of the installed games'),not unhealthy,
  tr(f'{verified}/{len(installed)} vérifié(s)', f'{verified}/{len(installed)} checked') if not unhealthy else ' · '.join(str(x.get('title')) for x in unhealthy[:5]),
  severity='warn' if unhealthy else 'fail',count=len(installed),unhealthy=unhealthy[:20]))
 # Readiness: report dependencies that are actually required by the
 # configured sources / installed runners, plus unfinished transactional moves.
 _stage(app,"dependencies")
 described,dep,installed_games,pending_moves,reg=await asyncio.to_thread(_host_facts,app,installed)
 dep_by={str(x.get('id')):x for x in (dep.get('items') or [])}
 source_types={str(x.get('type') or '') for x in described if x.get('enabled') is not False}
 runners={str((g or {}).get('runner') or '') for g in installed_games if g}
 required=[]
 if 'itch' in source_types: required.append(('butler','itch.io butler'))
 if 'gog' in source_types: required.append(('gogdl','GOGDL'))
 if 'umu' in runners: required.append(('umu','UMU'))
 # Python extracts ordinary ZIP/TAR itapp. RAR/7z and split ZIP/7z/RAR need
 # a real 7z-compatible extractor; surface that before the user starts a huge DL.
 if need_7zip:required.append(('7zip','7-Zip'))
 missing=[label for did,label in required if not (dep_by.get(did) or {}).get('available')]
 checks.append(app.target_smoke._check('rc47-dependencies',tr('Dépendances requises', 'Required dependencies'),not missing,
  tr('toutes disponibles', 'all available') if not missing else tr('manquantes : ', 'missing: ')+', '.join(missing),severity='warn',required=[x[0] for x in required]))
 checks.append(app.target_smoke._check('move-journal',tr('Transactions de déplacement', 'Move transactions'),not pending_moves,
  tr('aucune transaction inachevée', 'no unfinished transaction') if not pending_moves else tr(f'{len(pending_moves)} transaction(s) à récupérer', f'{len(pending_moves)} transaction(s) to recover'),severity='warn',count=len(pending_moves)))
 installed_plugins=list(reg.get('installed') or [])
 loaded_ids={str(x.get('id') or '') for x in described if x.get('loaded') is not False}
 bad_plugins=[str(x.get('id') or x.get('name') or '?') for x in installed_plugins if str(x.get('id') or '') not in loaded_ids]
 checks.append(app.target_smoke._check('provider-registry-integrity',tr('Providers externes vérifiés', 'External providers checked'),not bad_plugins,
  tr(f'{len(installed_plugins)} provider(s) externe(s) OK', f'{len(installed_plugins)} external provider(s) OK') if not bad_plugins else tr('bloqués : ', 'blocked: ')+', '.join(bad_plugins),severity='fail'))
 # Live provider probes for the two network providers. They only perform
 # read-only API checks (plus provider-health timestamps) and never resolve/install assets.
 _stage(app,'providers')
 for typ,label in (('github','GitHub Releases'),('flathub','Flathub API')):
  ids=[str(p.get('id')) for p in described if p.get('type')==typ and p.get('id') and p.get('enabled') is not False]
  if not ids:
   checks.append(app.target_smoke._check(f'{typ}-live',f'{label} live',False,tr(f'aucune source {typ} configurée', f'no {typ} source configured'),severity='warn',count=0))
   continue
  results=await asyncio.gather(*(asyncio.to_thread(app.providers.test_existing,pid) for pid in ids),return_exceptions=True)
  failures=[]
  for pid,r in zip(ids,results):
   if isinstance(r,Exception):failures.append(f'{pid}: {redact_text(r)}')
   elif not r.get('ok'):failures.append(tr(f'{pid}: {redact_text(r.get("error") or "échec")}', f'{pid}: {redact_text(r.get("error") or "failed")}'))
  checks.append(app.target_smoke._check(f'{typ}-live',f'{label} live',not failures,
   tr(f'{len(ids)} source(s) testée(s)', f'{len(ids)} source(s) tested') if not failures else ' · '.join(failures[:4]),severity='warn',count=len(ids)))
 _stage(app,'complete',len(checks),len(checks))
 summary=app.target_smoke.summarize(checks)
 return {'ok':summary['ok'],'summary':summary,'checks':checks,'installed':{'count':len(installed),'verified':verified,'unhealthy':unhealthy},'uid':base.get('uid')}
