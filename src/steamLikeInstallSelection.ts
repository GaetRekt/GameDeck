import { installSourcePlatformError } from './core/payloadPlatform';
import { compareReleaseVersions, sourceDateTimestamp, sourceSeeders } from './steamLikeMetadata';
import { sizeFilter, sourceProviderName, sourceSupportsTransport, triFilter } from './steamLikeInstallSource';
import { releaseVariant } from './steamLikeHypervisor';

export type InstallFiltersState={
  provider:string; version:string; transport:string; variant:string; size:string; coop:string; multi:string; online?:string; sortBy:string;
};

export function installableSource(s:any):boolean{
  if(installSourcePlatformError(s))return false;
  if(s?.source_identity?.state==='conflict')return false;
  if(String(s?.kind||'').toLowerCase()!=='metadata')return true;
  if(!String(s?.manifest_schema||'').startsWith('gamesourcehub-'))return false;
  return (Array.isArray(s?.download_uris)?s.download_uris:[]).some((x:any)=>['resolver','resolver-only'].includes(String(x?.kind||'').toLowerCase()));
}


export function initialInstallSourceIndex(sources:any[], initialIndex=0, predicate:(s:any)=>boolean=installableSource):number{
  const rows=Array.isArray(sources)?sources:[];
  const first=rows.findIndex(predicate);
  const start=Math.min(Math.max(0,initialIndex||0),Math.max(0,rows.length-1));
  return predicate(rows[start])||first<0?start:first;
}

export function installFilterOptions(sources:any[]){
  const rows=Array.isArray(sources)?sources:[];
  const providers=Array.from(new Set(rows.map(sourceProviderName))).sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
  const versions=Array.from(new Set(rows.map((s:any)=>String(s?.version||'').trim()||'__unknown__')))
    .sort((a,b)=>b.localeCompare(a,undefined,{numeric:true}));
  return {providers,versions};
}

export function visibleInstallSources(sources:any[], filters:InstallFiltersState){
  const rows=Array.isArray(sources)?sources:[];
  return rows.map((s:any,i:number)=>({s,i})).filter(({s})=>{
    const version=String(s?.version||'').trim()||'__unknown__';
    return (filters.provider==='*'||sourceProviderName(s)===filters.provider)
      && (filters.version==='*'||version===filters.version)
      && sourceSupportsTransport(s,filters.transport)
      && ((filters.variant||'*')==='*'||((filters.variant||'*')==='standard'?!releaseVariant(s)||releaseVariant(s)==='standard':releaseVariant(s)===filters.variant))
      && sizeFilter(s?.size_bytes,filters.size)
      && triFilter(s?.coop,filters.coop)
      && triFilter(s?.multiplayer,filters.multi)
      && triFilter(typeof s?.online_play?.declared==='boolean'?s.online_play.declared:undefined,filters.online||'*');
  }).sort((a,b)=>{
    if(filters.sortBy==='recent'){
      const byDate=sourceDateTimestamp(b.s)-sourceDateTimestamp(a.s);
      if(byDate)return byDate;
      const byVersion=compareReleaseVersions(b.s?.version,a.s?.version);
      return byVersion||a.i-b.i;
    }
    if(filters.sortBy==='size')return Number(b.s?.size_bytes||-1)-Number(a.s?.size_bytes||-1)||a.i-b.i;
    if(filters.sortBy==='date')return sourceDateTimestamp(b.s)-sourceDateTimestamp(a.s)||a.i-b.i;
    if(filters.sortBy==='seeders')return Number(sourceSeeders(b.s)??-1)-Number(sourceSeeders(a.s)??-1)||a.i-b.i;
    if(filters.sortBy==='version'){
      const byVersion=compareReleaseVersions(b.s?.version,a.s?.version);
      if(byVersion)return byVersion;
      const byDate=sourceDateTimestamp(b.s)-sourceDateTimestamp(a.s);
      return byDate||a.i-b.i;
    }
    return sourceProviderName(a.s).localeCompare(sourceProviderName(b.s),undefined,{numeric:true})||a.i-b.i;
  });
}

const FILTER_CHOICES:Record<string,string[]>={transport:['torrent','direct','local'],variant:['standard','hypervisor'],size:['lt10','10-50','50-100','gte100','unknown'],coop:['yes','no','unknown'],multi:['yes','no','unknown'],online:['yes','no','unknown']};
/** The filters that can change the list of releases: one of their choices keeps some releases and not all. A filter
 * that would keep everything or nothing whatever is picked is not shown (eight menus were); one that is
 * in force stays, so that it can be taken off. */
export function usefulInstallFilters(sources:any[], current:Partial<InstallFiltersState>={}):Record<string,boolean>{
  const rows=Array.isArray(sources)?sources:[],{providers,versions}=installFilterOptions(rows);
  const base:InstallFiltersState={provider:'*',version:'*',transport:'*',variant:'*',size:'*',coop:'*',multi:'*',online:'*',sortBy:'source'};
  const useful:Record<string,boolean>={provider:providers.length>1,version:versions.length>1};
  for(const [key,values] of Object.entries(FILTER_CHOICES))useful[key]=values.some(value=>{const kept=visibleInstallSources(rows,{...base,[key]:value}).length;return kept>0&&kept<rows.length;});
  for(const key of Object.keys(useful)){const value=(current as any)[key];if(value&&value!=='*')useful[key]=true;}
  return useful;
}
