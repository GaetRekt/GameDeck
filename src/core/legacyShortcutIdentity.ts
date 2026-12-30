/** Recognize only a generated GameDeck shortcut whose old quoting became its name. */
export function legacyShortcutRepairPlan(game:any,payload:any,info:any){
 const id=String(game?.id||''),title=String(game?.title||''),launcher=String(payload?.launcher||''),dir=String(payload?.start_dir||'');
 if(!game?.installed||!game?.adopted_shortcut||game?.steam_native_link||!/^gd-[a-f0-9]{16}$/.test(id))return null;
 if(!payload?.ok||payload.title!==title||!title.trim()||title.length>200||/[\x00-\x1f\x7f]/.test(title))return null;
 if(!dir.startsWith('/')||!dir.endsWith('/.local/share/gamedeck/launchers')||dir.split('/').includes('..')||/["\x00-\x1f\x7f]/.test(dir))return null;
 const basename='catalog-'+id+'.sh';if(launcher!==dir+'/'+basename)return null;
 const unquote=(x:any)=>String(x||'').trim().replace(/^"+|"+$/g,'');
 if(unquote(info?.title)!==basename||title===basename)return null;
 if(unquote(info?.executable)!==launcher||unquote(info?.start_dir).replace(/\/+$/,'')!==dir)return null;
 return {title,launcher,start_dir:dir};
}
