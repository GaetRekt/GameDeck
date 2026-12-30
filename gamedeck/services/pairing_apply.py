import json
import re
import urllib.parse

from ..core.external_metadata_igdb_auth import parse_credentials, valid_client_id, valid_client_secret
from ..core.i18n import tr


def apply_pairing(self,purpose,provider_id,text):
 if purpose=='steamgriddb':
  action='save'
  try:
   doc=json.loads(str(text or ''));action=str(doc.get('action') or 'save').casefold() if isinstance(doc,dict) else 'save'
  except (json.JSONDecodeError,ValueError):pass
  v=self._extract_secret(text,('steamgriddb_api_key','api_key','key'),512)
  if not v:return {'ok':False,'error':tr('Clé SteamGridDB invalide', 'Invalid SteamGridDB key')}
  if action in {'test','test_save'}:
   probe=self.steamgriddb.probe_key(v)
   if not probe.get('ok'):return {'ok':False,'error':probe.get('error') or tr('Test SteamGridDB refusé', 'SteamGridDB test refused')}
   if action=='test':return {'ok':True,'keep_open':True,'message':tr(f"✓ SteamGridDB répond · {probe.get('results',0)} résultat(s) de test", f"✓ SteamGridDB answers · {probe.get('results',0)} test result(s)")}
  r=self.settings.update({'steamgriddb_api_key':v});return {'ok':not r.get('error'),'error':r.get('error',''),'tested':action=='test_save'}
 if purpose=='debrid':   # The key from the phone only, never given back
  debrid=getattr(self,'debrid',None)
  if debrid is None:return {'ok':False,'error':tr('Service indisponible', 'Service unavailable')}
  provider=str(provider_id or '').strip().lower().replace('-','')
  action='save'
  try:
   doc=json.loads(str(text or ''));action=str(doc.get('action') or 'save').casefold() if isinstance(doc,dict) else 'save'
  except (json.JSONDecodeError,ValueError):pass
  v=self._extract_secret(text,('key','api_key','token'),256)
  from ..core.debrid import PROVIDERS
  name=PROVIDERS.get(provider,{}).get('name') or 'TorBox / Real-Debrid'
  if not v:return {'ok':False,'error':tr(f'Clé {name} invalide', f'Invalid {name} key')}
  if action in {'test','test_save'}:
   if not debrid.probe(provider,v):return {'ok':False,'error':tr(f'{name} refuse cette clé', f'{name} refuses this key')}
   if action=='test':return {'ok':True,'keep_open':True,'message':tr(f'{name} accepte la clé', f'{name} accepts the key')}
  r=debrid.store.set(provider,v)
  return {'ok':bool(r.get('ok')),'error':r.get('error',''),'tested':action=='test_save','debrid':{k:r.get(k) for k in ('configured','provider','name','set_at')}}
 if purpose=='itch':
  v=self._extract_secret(text,('itch_api_key','api_key','key','token'),2048)
  if not v:return {'ok':False,'error':tr('Clé itch.io invalide', 'Invalid itch.io key')}
  r=self.providers.itch_login(provider_id,v)
  return {'ok':bool(r.get('ok')),'error':r.get('error',''),'profile':(r.get('profile') or {}).get('user') if isinstance(r.get('profile'),dict) else None}
 if purpose=='registry':
  try:doc=json.loads(text)
  except (json.JSONDecodeError,ValueError):return {'ok':False,'error':tr('JSON attendu : url, key_id, public_key', 'JSON expected: url, key_id, public_key')}
  if not isinstance(doc,dict):return {'ok':False,'error':tr('Objet JSON attendu', 'JSON object expected')}
  r=self.registry_configure(str(doc.get('url') or ''),str(doc.get('key_id') or ''),str(doc.get('public_key') or doc.get('key') or ''),bool(doc.get('enabled',True)))
  return {'ok':bool(r.get('ok')),'error':r.get('error','')}
 if purpose=='igdb':
  action='save'
  try:
   doc=json.loads(str(text or ''));action=str(doc.get('action') or 'save').casefold() if isinstance(doc,dict) else 'save'
  except (json.JSONDecodeError,ValueError):doc=None
  cid,sec=parse_credentials(text)
  if not valid_client_id(cid):
   return {'ok':False,'error':tr('Client ID Twitch invalide. Coller le Client ID affiché dans Developer Console › Applications › Manage.', 'Invalid Twitch Client ID. Paste the Client ID shown in Developer Console › Applications › Manage.')}
  if not valid_client_secret(sec):
   return {'ok':False,'error':tr('Client Secret Twitch invalide. Coller le secret de la même application (un nouveau secret invalide l’ancien).', 'Invalid Twitch Client Secret. Paste the secret of the same application (a new secret voids the old one).')}
  probe={}
  if action in {'test','test_save'}:
   probe=self.external_meta.probe_igdb_credentials(cid,sec)
   if not probe.get('ok'):return {'ok':False,'error':probe.get('error') or tr('Test IGDB refusé', 'IGDB test refused')}
   if action=='test':return {'ok':True,'keep_open':True,'message':tr(f"✓ IGDB répond · exemple : {probe.get('sample') or 'OK'}", f"✓ IGDB answers · example: {probe.get('sample') or 'OK'}")}
  r=self.update_settings({'igdb_client_id':cid,'igdb_client_secret':sec})
  return {'ok':not r.get('error'),'error':r.get('error',''),'tested':action=='test_save','sample':probe.get('sample')}
 if purpose=='steam_web_api':
  v=self._extract_secret(text,('steam_web_api_key','key','api_key'),64)
  if not v or not re.fullmatch(r'[0-9A-Fa-f]{32}',v):return {'ok':False,'error':tr('Clé Web API Steam invalide (32 caractères hexadécimaux)', 'Invalid Steam Web API key (32 hexadecimal characters)')}
  r=self.update_settings({'steam_web_api_key':v});return {'ok':not r.get('error'),'error':r.get('error','')}
 if purpose=='plugin_update':
  up=getattr(self,'plugin_updater',None)
  if not up:return {'ok':False,'error':tr('Module de mise à jour indisponible', 'Update module unavailable')}
  raw=str(text or '').strip()
  try:doc=json.loads(raw)
  except (json.JSONDecodeError,ValueError):doc=None
  if not isinstance(doc,dict):
   # A plain repository URL: https://github.com/owner/name or https://forge/owner/name
   if not raw.startswith('https://') or len(raw)>512:return {'ok':False,'error':tr('Adresse HTTPS du dépôt ou JSON attendu', 'HTTPS address of the repository or JSON expected')}
   host=raw.split('/')[2].lower() if raw.count('/')>=4 else ''
   doc={'provider':'github' if host in ('github.com','www.github.com') else 'gitea','repo':raw}
  r=up.configure(doc)
  return {'ok':bool(r.get('ok')),'error':r.get('error','')}
 # "form-fill" purposes. Nothing is saved here: the validated value is returned to
 # the screen that opened the QR code, which fills its fields; the user then tests and
 # confirms with the usual buttons (same validation path as typing it in).
 if purpose=='source_url':
  raw=str(text or '').strip();fill={}
  try:doc=json.loads(raw)
  except (json.JSONDecodeError,ValueError):doc=None
  if isinstance(doc,dict):
   fill={'url':str(doc.get('url') or doc.get('location') or '').strip(),'name':str(doc.get('name') or '').strip()[:80],'type':str(doc.get('type') or '').strip(),'resolver_url':str(doc.get('resolver_url') or '').strip()}
  else:fill={'url':raw.splitlines()[0].strip() if raw else ''}
  url=fill.get('url','')
  try: parts=urllib.parse.urlsplit(url)
  except ValueError: parts=None
  if (not parts or parts.scheme!='https' or not parts.hostname or parts.username is not None or parts.password is not None
      or len(url)>2048 or any(c in url for c in ' \t\r\n\x00')):
   return {'ok':False,'error':tr('Adresse HTTPS sans identifiants attendue (ou JSON avec url, name, type)', 'HTTPS address without credentials expected (or JSON with url, name, type)')}
  if fill.get('type') and fill['type'] not in ('auto','manifest','hydra','gitea','github'):fill.pop('type')
  resolver=fill.get('resolver_url','')
  try: resolver_parts=urllib.parse.urlsplit(resolver) if resolver else None
  except ValueError: resolver_parts=None
  if resolver and (not resolver_parts or resolver_parts.scheme!='https' or not resolver_parts.hostname or resolver_parts.username is not None or resolver_parts.password is not None or len(resolver)>2048 or any(c in resolver for c in ' \t\r\n\x00')):return {'ok':False,'error':tr('resolver_url doit être une adresse HTTPS sans identifiants', 'resolver_url must be an HTTPS address without credentials')}
  return {'ok':True,'fill':{k:v for k,v in fill.items() if v}}
 if purpose=='qbittorrent':
  raw=str(text or '').strip()
  try:doc=json.loads(raw)
  except (json.JSONDecodeError,ValueError):doc=None
  action=str(doc.get('action') or 'save').casefold() if isinstance(doc,dict) else 'save'
  fill={'url':str(doc.get('url') or '').strip(),'username':str(doc.get('username') or doc.get('user') or '').strip(),'password':str(doc.get('password') or '')} if isinstance(doc,dict) else {'url':raw.splitlines()[0].strip() if raw else ''}
  if not re.fullmatch(r'https?://[^\s/@]+(:\d+)?(/[^\s]*)?',fill.get('url','')) or len(fill['url'])>512:
   return {'ok':False,'error':tr('Adresse de la WebUI attendue (ex. http://127.0.0.1:8080) ou JSON url/username/password', 'WebUI address expected (e.g. http://127.0.0.1:8080) or JSON url/username/password')}
  if len(fill.get('username',''))>128 or len(fill.get('password',''))>256:return {'ok':False,'error':tr('Identifiants trop longs', 'Credentials too long')}
  if action=='test':
   test=self.qbit.test_config(fill)
   return {'ok':bool(test.get('ok')),'keep_open':bool(test.get('ok')),'message':f"✓ qBittorrent Web API {test.get('webapi') or 'OK'}" if test.get('ok') else '', 'error':test.get('error','')}
  return {'ok':True,'fill':{k:v for k,v in fill.items() if v}}
 if purpose=='steam_store_url':
  raw=str(text or '').strip()
  m=re.search(r'store\.steampowered\.com/app/(\d{1,10})',raw) or re.search(r'steamcommunity\.com/app/(\d{1,10})',raw) or re.fullmatch(r'(\d{1,10})',raw)
  if not m or int(m.group(1))<=0:return {'ok':False,'error':tr('Lien de page Steam (store.steampowered.com/app/…) ou AppID attendu', 'Steam page link (store.steampowered.com/app/…) or AppID expected')}
  return {'ok':True,'fill':{'appid':int(m.group(1))}}
 if purpose=='text':
  raw=str(text or '').replace('\r\n','\n').strip()
  if not raw or len(raw)>4000 or '\x00' in raw:return {'ok':False,'error':tr('Texte vide ou trop long (4000 caractères max)', 'Empty or too long text (4000 characters max)')}
  return {'ok':True,'fill':{'text':raw}}
 if purpose=='magnet':
  v=str(text or '').strip()
  if not v.startswith('magnet:?') or len(v)>16384:return {'ok':False,'error':tr('Lien magnet invalide', 'Invalid magnet link')}
  r=self.qbit.add(v);return {'ok':bool(r.get('ok')),'error':r.get('error',''),'job_id':r.get('job_id')}
 return {'ok':False,'error':tr('Usage inconnu', 'Unknown purpose')}
