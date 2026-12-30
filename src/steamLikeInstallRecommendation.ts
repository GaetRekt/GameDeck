import { CONTENT_FULL, CONTENT_UPDATE_ONLY, compareReleaseVersions, sourceContentLabel, sourceDateTimestamp, sourceSeeders, sourceTransport } from './steamLikeMetadata';
import { installableSource } from './steamLikeInstallSelection';
import { isHypervisorRelease, sourceReadinessRank } from './steamLikeHypervisor';
import { releaseRunsOn } from './core/releasePresentationEvidence';

/** The newest Online-Fix release (45 GB to download, as much
 * again once unpacked) came first with 61 GB free; the next one, smaller, had a torrent without a peer; FitGirl, last,
 * worked. A release that cannot fit (twice its size: the download and the game) in the most room a drive has, and a
 * torrent that says no one shares it, now come after the ones that can work — still listed, never hidden. */
export function cannotFit(s:any, room?:number|null):boolean{
  const size=Number(s?.size_bytes||0);
  return !!room&&room>0&&size>0&&size*2>room;
}
export function nobodyShares(s:any):boolean{
  return sourceTransport(s)==='torrent'&&sourceSeeders(s)===0;
}
/** The most room one of the drives has, or null before they are read. */
export function mostRoom(drives:any[]|null|undefined):number|null{
  const free=(Array.isArray(drives)?drives:[]).map((d:any)=>Number(d?.free||0)).filter((n:number)=>Number.isFinite(n)&&n>0);
  return free.length?Math.max(...free):null;
}

/** Advisory best release for controller-first installs; the user still confirms with A. */
export function recommendedInstallSourceIndex(sources:any[], updateMode=false, room:number|null=null):number{
  const rows=(Array.isArray(sources)?sources:[]).map((s:any,i:number)=>({s,i})).filter(({s})=>installableSource(s)&&(updateMode||sourceContentLabel(s)!==CONTENT_UPDATE_ONLY));
  if(!rows.length)return -1;
  // « God of War Collection » among the releases of God of War is another game (its « 02.00 » passed for the newest version): a few
  // collections come after the others; when most releases say so, the game is one
  const several=(s:any)=>+/\b(collection|trilogy|anthology)\b/i.test(s?.title),few=rows.filter(r=>several(r.s)).length*2<=rows.length;
  const own=(s:any)=>releaseRunsOn(s)==='linux'&&sourceTransport(s)==='direct'&&String(s?.kind||'')!=='gsh-index'?0:1;
  rows.sort((a,b)=>{
    const ardy=sourceReadinessRank(a.s),brdy=sourceReadinessRank(b.s);const abad=ardy>=90?1:0,bbad=brdy>=90?1:0;if(abad!==bbad)return abad-bbad;
    const games=several(a.s)-several(b.s);if(few&&games)return games;
    const ah=isHypervisorRelease(a.s)?1:0,bh=isHypervisorRelease(b.s)?1:0;if(ah!==bh)return ah-bh;
    const afit=cannotFit(a.s,room)?1:0,bfit=cannotFit(b.s,room)?1:0;if(afit!==bfit)return afit-bfit;
    const alone=nobodyShares(a.s)?1:0,blone=nobodyShares(b.s)?1:0;if(alone!==blone)return alone-blone;
    // A game's own Linux build, offered as a direct download, before the releases that need Proton (SuperTux: the
    // official Linux download before the Windows torrents). A Linux repackage of a Windows game listed by an index
    // (its own Wine inside) keeps its place by date.
    const anat=own(a.s),bnat=own(b.s);if(anat!==bnat)return anat-bnat;
    const readiness=ardy-brdy;if(readiness)return readiness;
    if(!updateMode){
      const ac=sourceContentLabel(a.s),bc=sourceContentLabel(b.s);
      const af=ac===CONTENT_FULL?2:ac===CONTENT_UPDATE_ONLY?0:1;
      const bf=bc===CONTENT_FULL?2:bc===CONTENT_UPDATE_ONLY?0:1;
      if(af!==bf)return bf-af;
    }
    // Match the visible "récentes en haut" ordering: publication date is the
    // primary freshness signal, version breaks ties (or handles missing dates).
    const date=sourceDateTimestamp(b.s)-sourceDateTimestamp(a.s);if(date)return date;
    const version=compareReleaseVersions(b.s?.version,a.s?.version);if(version)return version;
    const as=Number(sourceSeeders(a.s)??-1),bs=Number(sourceSeeders(b.s)??-1);if(as!==bs)return bs-as;
    const at=sourceTransport(a.s),bt=sourceTransport(b.s);
    const ar=['direct','torrent','local'].includes(at)?1:0,br=['direct','torrent','local'].includes(bt)?1:0;if(ar!==br)return br-ar;
    const ak=Number(a.s?.size_bytes||0)>0?1:0,bk=Number(b.s?.size_bytes||0)>0?1:0;if(ak!==bk)return bk-ak;
    return a.i-b.i;
  });
  // The first one does not say what it weighs: the next one as good that does is advised, unless its version is an older one —
  // the player then knows whether the game fits before pressing A (God of War: « Taille non fournie » where 15 GB was known)
  const first=rows[0],weighs=(s:any)=>Number(s?.size_bytes||0)>0;
  if(weighs(first.s))return first.i;
  const kind=(s:any)=>[sourceReadinessRank(s),few?several(s):0,isHypervisorRelease(s),nobodyShares(s),own(s),sourceContentLabel(s)].join('|'),as=kind(first.s);
  const sized=rows.find(({s})=>weighs(s)&&!cannotFit(s,room)&&kind(s)===as&&(!s?.version||!first.s?.version||compareReleaseVersions(s.version,first.s.version)>=0));
  return (sized||first).i;
}
