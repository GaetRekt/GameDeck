"""Live IGDB credential probe used by the phone/web form without persistence."""
import urllib.error
import urllib.parse

from .external_metadata_igdb_auth import clean_credential, oauth_diagnostic, valid_client_id, valid_client_secret
from .external_metadata_shared import IGDB_TOKEN_URL, IGDB_GAMES_URL, _http_error_message
from .i18n import tr


def probe_igdb_credentials(client_id,client_secret,fetch_json_request):
    cid=clean_credential(client_id,max_len=96);secret=clean_credential(client_secret,max_len=160)
    if not valid_client_id(cid):return {'ok':False,'source':'igdb','stage':'oauth','error':tr('Client ID Twitch invalide', 'Invalid Twitch Client ID')}
    if not valid_client_secret(secret):return {'ok':False,'source':'igdb','stage':'oauth','error':tr('Client Secret Twitch invalide', 'Invalid Twitch Client Secret')}
    form=urllib.parse.urlencode({'client_id':cid,'client_secret':secret,'grant_type':'client_credentials'}).encode('ascii')
    stage='oauth'
    try:
        doc,_=fetch_json_request(IGDB_TOKEN_URL,method='POST',raw=form,headers={'Content-Type':'application/x-www-form-urlencoded','User-Agent':'GameDeck/2.2'},timeout=10)
        token=str((doc or {}).get('access_token') or '') if isinstance(doc,dict) else ''
        if not token:return {'ok':False,'source':'igdb','stage':'oauth','error':tr('Identifiants IGDB/Twitch refusés', 'IGDB/Twitch credentials refused')}
        stage='query'
        rows,_=fetch_json_request(IGDB_GAMES_URL,method='POST',raw=b'search "Portal 2"; fields name; limit 2;',timeout=10,headers={'Client-ID':cid,'Authorization':f'Bearer {token}','Accept':'application/json','Content-Type':'text/plain','User-Agent':'GameDeck/2.2'})
        names=[str(x.get('name') or '') for x in rows or [] if isinstance(x,dict) and x.get('name')] if isinstance(rows,list) else []
        if not names:return {'ok':False,'source':'igdb','stage':'query','error':tr('IGDB répond mais le test ne renvoie aucun jeu', 'IGDB answers but the test returns no game')}
        return {'ok':True,'source':'igdb','stage':'query','sample':names[0],'count':len(names)}
    except urllib.error.HTTPError as e:
        oauth=stage=='oauth';msg=_http_error_message(e,'Twitch OAuth' if oauth else 'IGDB').replace(secret,'***').replace(cid,'***')
        return {'ok':False,'source':'igdb','stage':stage,'error':oauth_diagnostic(msg) if oauth else msg}
    except Exception as e:
        msg=str(e).replace(secret,'***').replace(cid,'***')
        return {'ok':False,'source':'igdb','stage':stage,'error':oauth_diagnostic(msg) if stage=='oauth' else 'IGDB : '+msg}
