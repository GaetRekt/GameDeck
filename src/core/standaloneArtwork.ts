import {steamArtworkFrame} from './steamArtworkFrame';
import { GD_PICTURE, gdPictureRgba } from './gdLook';
/** A standalone client's shortcut (OpenRA, Odamex, CnCNet, UT, UT2004) has no catalogue entry to take pictures from:
 * GameDeck draws its cards once, when the shortcut is created; nothing is fetched. The console's ONE
 * fallback card, the same as NovaHome's (src/fallback.ts): the console's accent on its ink — never a colour drawn from the game's or
 * the client's name any more (the old hue gave each card a tint of its own: two looks for one rule) —, the client's short
 * name in the accent at the top, the title at the bottom without « · client »; no « GameDeck » in the picture; the hero has no
 * text. A picture is drawn once in Steam's file, so its colours are values (core/gdLook.ts GD_PICTURE: Escales' amber on its
 * graphite ink, the hue of Steam's library where these cards show — a look chosen later cannot reach a PNG). The words are sized for the SMALLEST place Steam shows the card at on the television:
 * The cover is shown 105 px wide in the home's « Derniers jeux joués », where a card sized for
 * 170 px put the client's name at about 10 px and the title at 12; the wide capsule about 280 px. Never under 16 px there:
 * fewer words per line, each line cut to the card's width. Cards drawn by an older design are drawn again once
 * (redrawStandaloneCards). */
export const CARDS:Record<string,{w:number;h:number;type:number}>={cover:{w:600,h:900,type:0},hero:{w:1920,h:620,type:1},header:{w:920,h:430,type:3}};
/** The ink, the accent and the title's light text of a drawn card (core/gdLook.ts GD_PICTURE). */
export const INK=GD_PICTURE.ink,ACCENT=GD_PICTURE.accent,TEXT=GD_PICTURE.text;
const FONT='px "Fira Sans",sans-serif';
/** The design of the drawn cards: a card drawn under an older one is drawn again. 4: a content that is a Steam game
 * (Unreal Tournament, UT2004) wears that game's official pictures, the drawn card only for what Steam lacks. 5 (palettes,
 * 23/12): the console's amber on its graphite ink in place of the former mint, and no glow behind the hero. */
export const CARD_DESIGN=5;
/** How wide Steam shows each card at its smallest on the console's television (CSS px), to size its words. */
export const SHOWN:Record<string,number>={cover:105,header:280};
/** The size in the picture of a text that shows at `px` CSS pixels once Steam scales the card down to its place. */
export const shownAt=(kind:string,px:number)=>Math.ceil(px*CARDS[kind].w/(SHOWN[kind]||CARDS[kind].w));
/** Words in lines of at most `max` characters, `rows` lines at most (the last one ends with « … » when cut). */
export function lines(text:string,max:number,rows:number):string[]{
 const out:string[]=[];let line='';
 for(const word of String(text||'').split(/\s+/).filter(Boolean)){if(!line)line=word;else if((line+' '+word).length<=max)line+=' '+word;else{out.push(line);line=word;}}
 if(line)out.push(line);
 return out.length>rows?[...out.slice(0,rows-1),out.slice(rows-1).join(' ').slice(0,Math.max(1,max-1)).trimEnd()+'…']:out;
}
/** « Unreal Tournament 2004 · OldUnreal » → « Unreal Tournament 2004 ». */
export function bareTitle(title:string,client:string):string{const t=String(title||'').trim(),c=String(client||'').trim();return c&&t.toLowerCase().endsWith(' · '+c.toLowerCase())?t.slice(0,t.length-c.length-3).trim():t;}
const png=(canvas:any)=>String(canvas.toDataURL('image/png')).replace(/^data:image\/png;base64,/,'');
/** One card as PNG base64 (without the data: prefix), drawn on `canvas`: the ink lit by the accent at the top (NovaHome's
 * `linear-gradient(165deg, accent 16 % → 6 % at 55 % → ink)`); the hero, which has no text, is that light alone — no glow. */
export function drawCard(canvas:any,kind:string,title:string,client:string):string{
 const {w,h}=CARDS[kind];canvas.width=w;canvas.height=h;const g=canvas.getContext('2d'),lit=(a:number)=>gdPictureRgba(ACCENT,a);
 g.fillStyle=INK;g.fillRect(0,0,w,h);
 const a=75*Math.PI/180,dx=Math.cos(a)*h/2,dy=Math.sin(a)*h/2,lin=g.createLinearGradient(w/2-dx,h/2-dy,w/2+dx,h/2+dy);
 lin.addColorStop(0,lit(0.16));lin.addColorStop(0.55,lit(0.06));lin.addColorStop(1,lit(0));g.fillStyle=lin;g.fillRect(0,0,w,h);
 if(kind==='hero')return png(canvas);
 const tall=kind==='cover',pad=Math.round(Math.min(w,h)*0.07),tag=shownAt(kind,16),size=shownAt(kind,tall?16:19);
 if(client){g.textBaseline='top';g.fillStyle=ACCENT;g.font=`700 ${tag}`+FONT;g.fillText(fit(g,client,w-2*pad),pad,pad);}
 const per=Math.max(6,Math.floor((w-2*pad)/(size*0.56))),rows=lines(bareTitle(title,client),per,tall?4:2);g.textBaseline='alphabetic';g.fillStyle=TEXT;g.font=`700 ${size}`+FONT;
 let y=h-pad-(rows.length-1)*size*1.15;for(const row of rows){g.fillText(fit(g,row,w-2*pad),pad,y);y+=size*1.15;}
 return png(canvas);
}
/** A short name that fits the card's width, cut with « … » (a client's name is short; a measure the canvas cannot give keeps it). */
function fit(g:any,text:string,room:number):string{
 let out=String(text||'');
 try{while(out.length>2&&g.measureText?.(out)?.width>room)out=out.slice(0,-2)+'…';}catch{/* kept */}
 return out;
}
/** One official picture of a Steam game, as the backend serves it (base64), or null. */
export type SteamArt=(kind:string)=>Promise<any>;
/** The official picture ready for Steam: a cover standing in for a missing hero framed in the hero's band; a WebP
 * never reaches Steam. Null when there is none. */
async function official(kind:string,steamArt?:SteamArt):Promise<{base64:string;type:string}|null>{
 if(!steamArt)return null;
 try{
  const a=await steamArt(kind);if(!a?.ok||!a.base64)return null;
  const ready=a.source_kind?await steamArtworkFrame(a,kind):a,type=String(ready.image_type||'').toLowerCase();
  return ['png','jpg','jpeg'].includes(type)?{base64:String(ready.base64),type:type==='jpeg'?'jpg':type}:null;
 }catch{return null;}
}
/** Cover, hero and wide capsule for a standalone shortcut (and the logo when its content is a Steam game); returns how
 * many drawn or official cards Steam took. Never throws. */
export async function dressStandaloneShortcut(appId:number,title:string,client:string,make=()=>(globalThis as any).document?.createElement?.('canvas'),storage:any=(globalThis as any).localStorage,steamArt?:SteamArt):Promise<number>{
 const apps=(globalThis as any).SteamClient?.Apps;let set=0;
 if(!apps?.SetCustomArtworkForApp||!Number.isInteger(appId))return 0;
 for(const kind of Object.keys(CARDS)){
  try{
   const own=await official(kind,steamArt);
   if(own){await Promise.resolve(apps.SetCustomArtworkForApp(appId,own.base64,own.type,CARDS[kind].type));set++;continue;}
   const canvas=make();if(!canvas)return set;await Promise.resolve(apps.SetCustomArtworkForApp(appId,drawCard(canvas,kind,title,client),'png',CARDS[kind].type));set++;
  }
  catch{/* a picture Steam refuses leaves the others */}
 }
 const logo=await official('logo',steamArt);   // Steam writes the title on the hero when a shortcut has no logo
 if(logo)try{await Promise.resolve(apps.SetCustomArtworkForApp(appId,logo.base64,logo.type,2));}catch{/* the title stays */}
 if(set===Object.keys(CARDS).length)remember(storage,appId);
 return set;
}
const DESIGNS='gamedeck:standalone-card-design';
function drawn(storage:any):Record<string,number>{try{const v=JSON.parse(storage?.getItem?.(DESIGNS)||'{}');return v&&typeof v==='object'?v:{};}catch{return {};}}
function remember(storage:any,appId:number){try{const v=drawn(storage);v[String(appId)]=CARD_DESIGN;storage?.setItem?.(DESIGNS,JSON.stringify(v));}catch{/* drawn again next time */}}
/** The standalone shortcuts of the account (`get_community_launcher_shortcuts` › standalone) whose cards were drawn by an
 * older design, drawn again once in the console's one card; returns how many. A shortcut identifier only, 64 at most. */
export async function redrawStandaloneCards(cards:unknown,make?:()=>any,storage:any=(globalThis as any).localStorage,call?:(method:string,args:any[])=>Promise<any>):Promise<number>{
 const done=drawn(storage);let n=0;
 for(const c of (Array.isArray(cards)?cards:[]).slice(0,64)){
  const id=Number((c as any)?.app_id),steam=Number((c as any)?.steam_appid||0);
  if(!Number.isInteger(id)||id<0x80000000||id>0xffffffff||done[String(id)]===CARD_DESIGN)continue;
  const art=call&&Number.isInteger(steam)&&steam>0?(kind:string)=>call('steam_app_artwork',[steam,kind]):undefined;
  if(await dressStandaloneShortcut(id,String((c as any).title||''),String((c as any).client||''),make,storage,art)===Object.keys(CARDS).length)n++;
 }
 return n;
}
