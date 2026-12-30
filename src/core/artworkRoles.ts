/** Role evidence accompanies stable URLs; no image fetch or cache-busting query. */
const roles:Record<string,string>={cover:'cover',portrait:'cover',grid:'cover',poster:'cover',hero:'hero',background:'hero',backdrop:'hero',wide:'hero',header:'header',banner:'header',logo:'logo',icon:'icon'};
function url(value:any):string{if(typeof value!=='string'||value.length>4096||/[\s<>"']/.test(value))return '';try{const u=new URL(value);return u.protocol==='https:'&&!u.username&&!u.password?value:'';}catch{return '';}}
function score(kind:string,meta:any):number{if(meta?.manual===true)return 100;const role=roles[String(meta?.role||'').toLowerCase()];if(role&&role!==kind)return -1;if(kind==='cover'&&meta?.width>0&&meta?.height>0)return meta.width>meta.height?0:4;return (role===kind?3:1)-(meta?.role_quality==='fallback'?1:0);}
export function projectArtwork(record:any):{artwork:Record<string,string>;artwork_meta:Record<string,any>}{
 const artwork:Record<string,string>={},artwork_meta:Record<string,any>={};
 for(const [slot,raw] of Object.entries(record?.artwork||{}).slice(0,16)){
  const evidence=record?.artwork_meta?.[slot],known=evidence&&(!evidence.url||evidence.url===raw)?evidence:{};
  const value:any=raw&&typeof raw==='object'?raw:{...known,url:raw};
  const role=roles[String(value.role||'').toLowerCase()],kind=value.manual===true?roles[slot]:(role||roles[slot]);
  const address=url(value.url||value.href);if(!kind||!address)continue;
  const meta:Record<string,any>={};
  for(const key of ['role','catalogRole','role_quality','provider','key','revision','content_sha256'])if(typeof value[key]==='string'&&value[key].length<=256)meta[key]=value[key];
  if(typeof value.manual==='boolean')meta.manual=value.manual;
  for(const key of ['width','height'])if(Number.isSafeInteger(value[key])&&value[key]>0&&value[key]<=100000)meta[key]=value[key];
  if(Object.keys(meta).length){meta.url=address;meta.role=role||kind;}
  if(artwork[kind]&&score(kind,meta)<=score(kind,artwork_meta[kind]))continue;
  artwork[kind]=address;if(Object.keys(meta).length)artwork_meta[kind]=meta;
 }
 return {artwork,artwork_meta};
}
export function mergeArtwork(current:any,incoming:any):{artwork:Record<string,string>;artwork_meta:Record<string,any>}{
 const base=projectArtwork(current),next=projectArtwork(incoming),manual=new Set(current?.artwork_manual||[]);
 for(const [kind,address] of Object.entries(next.artwork)){
  const old=base.artwork_meta[kind]||{},meta=next.artwork_meta[kind]||{};
  if(manual.has(kind)||score(kind,meta)<score(kind,old)||score(kind,meta)<0)continue;
  base.artwork[kind]=address;if(Object.keys(meta).length)base.artwork_meta[kind]=meta;else delete base.artwork_meta[kind];
 }
 return base;
}
