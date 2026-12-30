import asyncio
from pathlib import Path
from .base import Provider
from ..integrations.butlerd import ItchService

class ItchProvider(Provider):
    def __init__(self,cfg,home,settings_dir,user_context=None):
        self.id=cfg['id'];self.name=cfg.get('name') or 'itch.io';self.enabled=cfg.get('enabled',True);self.type='itch'
        self.cfg=cfg;self.service=ItchService(home,settings_dir,cfg.get('butler_path',''),user_context);self._cache={}
    def describe(self):
        return {'id':self.id,'name':self.name,'enabled':self.enabled,'type':'itch','butler_path':self.service.butler_path,'connected':bool(self.service.db_path.exists())}
    async def search(self,q):
        items,_=await asyncio.to_thread(self.service.search_owned,q);out=[]
        for key in items:
            g=(key or {}).get('game') or {};gid=str(g.get('id',''))
            if not gid:continue
            self._cache[gid]=g;cover=g.get('coverUrl') or g.get('stillCoverUrl')
            art={'cover':cover} if isinstance(cover,str) and cover.startswith('http') else {}
            out.append({'provider':self.id,'id':gid,'title':g.get('title') or f'itch.io {gid}','version':'itch.io','description':g.get('shortText') or g.get('descriptionPlainText') or '', 'artwork':art})
        return out
    def _variant(self,game,upload,gid):
        uid=str(upload.get('id') or upload.get('uploadId') or upload.get('filename') or 'default')
        name=str(upload.get('displayName') or upload.get('filename') or upload.get('name') or 'itch.io')
        return {'provider':self.id,'id':f'{gid}::{uid}','base_id':str(gid),'title':game.get('title') or f'itch.io {gid}','version':name,'asset':upload.get('filename') or name,'description':game.get('shortText') or '', 'itch_upload_id':uid}
    async def variants(self,gid):
        base=str(gid).split('::',1)[0];game,uploads=await asyncio.to_thread(self.service.get_game_and_upload,base)
        return [self._variant(game,u,base) for u in uploads]
    async def resolve(self,gid):
        raw=str(gid);parts=raw.split('::',1);base=parts[0];wanted=parts[1] if len(parts)>1 else ''
        game,uploads=await asyncio.to_thread(self.service.get_game_and_upload,base)
        if not uploads:return None
        upload=next((u for u in uploads if str(u.get('id') or u.get('uploadId') or u.get('filename') or 'default')==wanted),None) if wanted else uploads[0]
        if not upload:return None
        cover=game.get('coverUrl') or game.get('stillCoverUrl');art={'cover':cover} if isinstance(cover,str) and cover.startswith('http') else {}
        return {'provider':self.id,'id':f'itch-{base}','external_id':str(base),'title':game.get('title') or f'itch.io {base}','version':str(upload.get('displayName') or upload.get('filename') or 'itch.io'),
                'kind':'itch','runner':'native','description':game.get('shortText') or '', 'artwork':art,'itch_game':game,'itch_upload':upload,
                'butler_path':self.service.butler_path,'butler_db':str(self.service.db_path)}
