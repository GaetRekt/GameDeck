/** Only the exact generated pair wrapper may be normalised or recovered. */
export function shortcutId(value:any):number{
 const raw=typeof value==='number'?value:typeof value==='string'&&/^-?\d{1,10}$/.test(value)?Number(value):0;
 if(!Number.isInteger(raw)||raw< -0x80000000||raw>0xffffffff)return 0;
 const id=raw<0?raw+0x100000000:raw;return id>=0x80000000?id:0;
}
export function generatedCommunityName(value:any,launcher:string):boolean{
 const base=launcher.split('/').pop()||'';
 return !!base&&[base,base+'"','"'+base+'"'].includes(String(value||''));
}
export function ownsCommunityExecutable(details:any,launcher:string):boolean{
 let value=String(details?.strShortcutExe||'').trim();
 for(let i=0;i<2&&value.startsWith('"')&&value.endsWith('"');i++)value=value.slice(1,-1);
 return value===launcher;
}
