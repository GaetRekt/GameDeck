import type { CatalogGame } from './steamCatalogTypes';

export const mergeCatalogDelta=(rows:CatalogGame[],delta:any[]):CatalogGame[]=>{
  if(!Array.isArray(delta)||!delta.length)return rows;
  const changed=new Map(delta.filter((x:any)=>x&&x.id).map((x:any)=>[String(x.id),x as CatalogGame]));
  return rows.map((row)=>changed.get(String(row.id))||row);
};

export const catalogRank=(g:CatalogGame)=>
  (g.installed?4:0)+(g.stale?0:2)+Math.min(1,Number(g.source_count||g.sources?.length||0));

/** A light row leaves out what is false or empty: the two that readers tell from « not known » are said again. */
const whole=(rows:any[]):CatalogGame[]=>{for(const g of rows){if(!g)continue;g.installed??=false;g.stale??=false;g.sources??=[];}return rows;};
/** The light catalogue in one answer, asked page by page (4 000 games at a time instead of 54 MB in one piece, whose reading
 * held Steam's interface). A catalogue that changes meanwhile is read again from its start, three times at most; null then:
 * what was held stays. A refusal is given as it is. */
export async function readLightCatalog(ask:(known:string,version:string,offset:number)=>Promise<any>,known:string):Promise<any>{
  for(let tries=0;tries<3;tries++){
    const first=await ask(known,'',0);
    if(first?.rpc_error||!first?.ok||!Array.isArray(first.rows)){if(Array.isArray(first?.delta))whole(first.delta);return first;}
    const rows:CatalogGame[]=whole(first.rows);let next=Number(first.next||0),restart=false;
    while(next>0){
      const page=await ask(known,String(first.version||''),next);
      if(page?.rpc_error||!page?.ok)return page;
      if(page.restart||!Array.isArray(page.rows)||!page.rows.length){restart=true;break;}
      for(const g of whole(page.rows))rows.push(g);
      next=Number(page.next||0);
    }
    if(!restart)return {...first,rows};
  }
  return null;
}
/** One reading at a time: those who ask during one share the next, which sees what they changed. */
export function oneAtATime<T>(read:()=>Promise<T>):()=>Promise<T>{
  let reading:Promise<T>|null=null,following:Promise<T>|null=null;
  const ask=():Promise<T>=>{
    if(!reading){const now=read().finally(()=>{if(reading===now)reading=null;});reading=now;return now;}
    if(!following){const next=reading.catch(()=>undefined).then(()=>{following=null;return ask();});following=next;}
    return following;
  };
  return ask;
}
