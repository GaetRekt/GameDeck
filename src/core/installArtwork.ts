/** A catalog shortcut is not an official Steam app: continue to the source identity. */
export function installArtworkCandidates(source:any,steamAppId:number,game?:any):string[] {
  const art=source?.artwork||{},out:string[]=[];
  const push=(raw:any)=>{if(typeof raw!=='string')return;try{const u=new URL(raw);if(u.protocol==='https:'&&!u.username&&!u.password&&!out.includes(u.href))out.push(u.href);}catch{}};
  if(source?.artwork_manual?.includes('cover'))push(art.cover);
  if(game?.artwork_manual?.includes('cover'))push(game?.artwork?.cover);
  const aid=[steamAppId,source?.steam_appid,source?.store_appid,source?.external_ids?.steam_appid,game?.store_appid].map(Number).find(n=>Number.isSafeInteger(n)&&n>0&&n<0x80000000);
  if(aid){push(`https://steamcdn-a.akamaihd.net/steam/apps/${aid}/library_600x900_2x.jpg`);push(`https://cdn.cloudflare.steamstatic.com/steam/apps/${aid}/library_600x900_2x.jpg`);}
  push(art.igdb_cover);push(art.cover);push(art.header);push(art.hero);
  const known=game?.artwork||{};push(known.igdb_cover);push(known.cover);push(known.header);push(known.hero);return out;
}

export function installArtworkLoaded(img:HTMLImageElement) {
  img.parentElement?.setAttribute('data-gd-art-shape',img.naturalWidth>img.naturalHeight?'landscape':'portrait');
}
