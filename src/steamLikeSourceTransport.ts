const NON_INSTALLABLE_HTTP_KINDS=new Set(['hoster','ddl','landing','page','website','metadata','external','resolver','resolver-only']);

function uriTransport(row:any):'torrent'|'direct'|'none'{
  const url=String(row?.url||row?.uri||'').trim().toLowerCase();
  const kind=String(row?.kind||'').trim().toLowerCase();
  if(url.startsWith('magnet:'))return 'torrent';
  if(!url.startsWith('https://'))return 'none';
  const path=url.split(/[?#]/,1)[0];
  if(path.endsWith('.torrent'))return 'torrent';
  if(NON_INSTALLABLE_HTTP_KINDS.has(kind))return 'none';
  return 'direct';
}

export function sourceTransport(s:any):'torrent'|'direct'|'local'|'unknown'{
  const explicitUri=String(s?.uri||s?.url||'').trim();
  if(explicitUri){
    const fromUri=uriTransport({url:explicitUri,kind:s?.kind});
    if(fromUri!=='none')return fromUri;
  }
  const transport=String(s?.transport||'').toLowerCase();
  const kind=String(s?.kind||'').toLowerCase();
  if(kind==='torrent'||transport==='magnet'||transport==='torrent-url'||transport==='torrent-file')return 'torrent';
  if(kind==='http'||kind==='direct'||transport==='http'||transport==='https'||transport==='direct'||transport==='gamesourcehub-resolver')return 'direct';
  if(kind==='local'||kind==='flatpak')return 'local';
  return 'unknown';
}

function hostService(value:any):string{
  const raw=String(value||'').trim();
  if(/^[a-z][a-z0-9+.-]*:(?!\/\/|\d)/i.test(raw))return '';
  const aliases:Array<[string,string]>=[
    ['gofile.io','GoFile'],['mediafire.com','MediaFire'],['mega.nz','MEGA'],['mega.io','MEGA'],['1fichier.com','1fichier'],
    ['pixeldrain.com','PixelDrain'],['buzzheavier.com','Buzzheavier'],['qiwi.gg','Qiwi'],['drive.google.com','Google Drive'],
    ['dropbox.com','Dropbox'],['workupload.com','Workupload'],['krakenfiles.com','KrakenFiles'],['mixdrop','MixDrop'],['datanodes.to','Datanodes'],['vikingfile.com','VikingFile'],['vik1ngfile.site','VikingFile'],['filekeeper.net','FileKeeper'],['fuckingfast.co','FuckingFast'],['rootz.so','Rootz'],['archive.org','Archive.org'],['swiftuploads.com','SwiftUploads'],['up-4ever.net','Up-4ever'],['file-me.top','File-me'],['file-me.com','File-me'],['zovo.to','Zovo'],
  ];
  for(const [,label] of aliases)if(raw.toLowerCase()===label.toLowerCase())return label;
  let host='';
  try{const parsed=new URL(raw.includes('://')?raw:`https://${raw}`);if(!['https:','http:'].includes(parsed.protocol))return '';host=parsed.hostname.toLowerCase().replace(/^www\./,'');}catch{return '';}
  for(const [token,label] of aliases)if(host===token||host.endsWith(`.${token}`))return label;
  return host.slice(0,80);
}

function sourceHostServices(s:any):string[]{
  const declared=Array.isArray(s?.method_hosts)?s.method_hosts:[];const out:string[]=[];
  for(const raw of declared){const v=hostService(raw);if(v&&!out.includes(v))out.push(v);}
  if(out.length)return out.slice(0,8);
  for(const x of (Array.isArray(s?.download_uris)?s.download_uris:[])){const v=hostService(x?.host||x?.url||'');if(v&&!out.includes(v))out.push(v);}
  return out.slice(0,8);
}

export function transportLabel(s:any):string{
  const t=sourceTransport(s);
  if(t==='torrent')return '🧲 TORRENT · qBittorrent';
  if(t==='direct'){const hosts=sourceHostServices(s);return `⬇ DIRECT${hosts.length?' · '+hosts.slice(0,2).join(' + '):''} · aria2c`;}
  return t==='local'?'LOCAL':'';   // « TRANSPORT INCONNU » no more — the caller says « À déterminer » in the player's language
}
export function sourceUriRows(s:any):any[]{return Array.isArray(s?.download_uris)?s.download_uris.filter(Boolean):[];}

export function sourceSupportsTransport(s:any,wanted:string):boolean{
  if(!wanted||wanted==='*')return true;
  if(wanted==='local')return sourceTransport(s)==='local';
  // Compact GSH index rows can advertise Direct + Torrent without carrying the
  // authoritative URIs. The source filter must not hide such a release just because its
  // preferred/base transport happens to be the other method.
  const methods=Array.isArray(s?.download_options_summary?.methods)?s.download_options_summary.methods.map((x:any)=>String(x||'').trim().toLowerCase()):[];
  if(wanted==='torrent'&&methods.some((x:string)=>['torrent','magnet','torrent-url','torrent_file'].includes(x)))return true;
  if(wanted==='direct'&&methods.some((x:string)=>['direct','http','https','hoster','aria2','resolver','runtime'].includes(x)))return true;
  const rows=sourceUriRows(s);
  if(rows.length)return rows.some(row=>uriTransport(row)===wanted||(wanted==='direct'&&['resolver','resolver-only'].includes(String(row?.kind||'').toLowerCase())));
  const explicitUri=String(s?.uri||s?.url||'').trim();
  if(explicitUri){
    const fromUri=uriTransport({url:explicitUri,kind:s?.kind});
    if(fromUri!=='none')return fromUri===wanted;
  }
  return sourceTransport(s)===wanted;
}
export function safeHost(value:any):string{try{return String(new URL(String(value||'')).hostname||'').slice(0,160);}catch{return '';}}
export function sourceHosts(s:any):string[]{return sourceHostServices(s);}
export function archiveLike(s:any):boolean{
  const names:string[]=[String(s?.filename||'')];
  for(const p of (Array.isArray(s?.parts)?s.parts:[]))names.push(String(p?.filename||p?.url||''));
  for(const u of sourceUriRows(s))names.push(String(u?.filename||u?.url||''));
  return names.some(x=>/\.(?:zip|rar|7z|tar|tgz|tar\.gz|tar\.xz|tar\.bz2|zst)(?:\.\d+)?(?:[?#].*)?$/i.test(x));
}
