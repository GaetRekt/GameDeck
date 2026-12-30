import urllib.parse
from .secure_fetch import fetch_json as _secure_fetch_json
from .redaction import redact_text


def _fetch_json(*args,**kwargs):
    from . import store_metadata as public
    return getattr(public,'fetch_json',_secure_fetch_json)(*args,**kwargs)


class StoreAppIndexFetchMixin:
    STORE_APPLIST_URL='https://api.steampowered.com/IStoreService/GetAppList/v1/'
    web_api_key=None

    def _download_app_list(self):
        key=''
        try:key=str((self.web_api_key() if callable(self.web_api_key) else '') or '').strip()
        except Exception:key=''
        headers={'User-Agent':'GameDeck/2.2','Accept':'application/json'}
        if not key:
            remote,_=_fetch_json(self.APP_LIST_URL,headers=headers,timeout=60,max_bytes=self.APP_LIST_MAX_BYTES)
            return remote
        apps=[];last=0
        try:
            for _ in range(40):
                q=urllib.parse.urlencode({'key':key,'max_results':50000,'last_appid':last,'include_games':'true',
                                          'include_dlc':'false','include_software':'false','include_videos':'false','include_hardware':'false'})
                doc,_=_fetch_json(self.STORE_APPLIST_URL+'?'+q,headers=headers,timeout=60,max_bytes=self.APP_LIST_MAX_BYTES)
                resp=doc.get('response') if isinstance(doc,dict) else None
                if not isinstance(resp,dict):break
                for x in resp.get('apps') or []:
                    if isinstance(x,dict) and x.get('appid') and x.get('name'):apps.append({'appid':int(x['appid']),'name':str(x['name'])})
                if not resp.get('have_more_results'):break
                nxt=int(resp.get('last_appid') or 0)
                if nxt<=last:break
                last=nxt
        except Exception as ex:
            msg = redact_text(str(ex).replace(key, 'GAMEDECK_KEY_REDACTED'))
            raise RuntimeError(msg.replace('GAMEDECK_KEY_REDACTED', '***')) from None
        return {'applist':{'apps':apps},'source':'IStoreService'}
