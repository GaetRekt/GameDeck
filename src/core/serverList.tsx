import {Focusable} from '@decky/ui';
import { GdButton } from '../ui/gd';
import {KEYS,distance,fill,label,next,type Filters} from './serverFilters';
import { tr } from './i18n';
import { gx } from './gdLook';

/**
 * What a public server says, shown in colour, and the buttons that filter the list. The mode, the map by its name, how full the server is — grey when empty, green, orange from three quarters,
 * red when full —, how far it is — green under 60 ms, orange, red from 120 ms —, and what else it says of the game:
 * hardcore, bots, the round a zombies game has reached, a password, another client version. Colours never carry the
 * information alone: each is written out.
 * On a screen under 420 px high the filters stand on one line that follows the focus, so the first server stays in view.
 * The picture of the map, when the game ships one (backend: community_map_image): asked for the maps of the
 * list, twelve at a time, the most served first, and shown at the left of each server. No picture, no empty frame.
 */
export const SERVER_LIST_CSS=`
.gd-server-filters{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 4px}
.gd-launch-mode-dialog .gd-server-filters button.gd-server-filter[role=button],.gd-server-filters button.gd-server-filter[role=button]{flex:1 1 180px;min-width:0;min-height:44px;padding:8px 12px;font-size:16px;text-align:left}
.gd-server-facts{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;font-size:16px;opacity:1!important}
.gd-server-facts>span{padding:1px 8px;border-radius:10px;background:color-mix(in srgb,currentColor 12%,transparent);white-space:nowrap;opacity:1}
.gd-server-facts>span[data-gd-fill=empty]{opacity:.7}
.gd-server-facts>span[data-gd-fill=open],.gd-server-facts>span[data-gd-ping=near]{background:color-mix(in srgb,${gx.ok} 45%,${gx.ink});color:${gx.text}}
.gd-server-facts>span[data-gd-fill=busy],.gd-server-facts>span[data-gd-ping=mid]{background:color-mix(in srgb,${gx.warn} 45%,${gx.ink});color:${gx.text}}
.gd-server-facts>span[data-gd-fill=full],.gd-server-facts>span[data-gd-ping=far]{background:color-mix(in srgb,${gx.error} 45%,${gx.ink});color:${gx.text}}
.gd-server-facts>span[data-gd-mode]{background:color-mix(in srgb,${gx.accent} 22%,${gx.ink});color:${gx.accent}}
.gd-server-facts>span[data-gd-locked]{background:color-mix(in srgb,${gx.text} 39%,${gx.ink});color:${gx.text}}
.gd-server-note{font-size:var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)));opacity:.75}
button[data-gd-server-locked]{opacity:.6}
.gd-server-row{display:flex;gap:14px;align-items:center;width:100%;min-width:0}
.gd-server-text{display:flex;flex-direction:column;align-items:flex-start;gap:6px;min-width:0;flex:1}
.gd-server-map{flex:none;width:128px;height:72px;border-radius:6px;object-fit:cover;background:color-mix(in srgb,currentColor 10%,transparent)}
@media (max-height:420px){
.gd-server-filters{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;margin:6px 0 0}
.gd-launch-mode-dialog .gd-server-filters button.gd-server-filter[role=button],.gd-server-filters button.gd-server-filter[role=button]{flex:0 0 auto;min-height:40px;white-space:nowrap}
.gd-launch-mode-dialog button.gd-launch-servers-refresh[role=button]{min-height:40px;padding-block:8px}
.gd-launch-mode-dialog .gd-launch-servers{margin-top:8px}
.gd-launch-mode-dialog button.gd-launch-server[role=button]{padding:6px 16px}
.gd-server-map{display:none}
}
`;
const WHY:Record<string,string>={password:tr('mot de passe','password'),version:tr('autre version du client','other client version'),started:tr('partie commencée','game started'),account:tr('compte du client requis','client account required'),iwad:tr('autre jeu requis','another game needed'),count:tr('nombre de joueurs impossible','impossible player count')};

type BarProps={filters:Filters;rows:any[];disabled?:boolean;onChange:(filters:Filters)=>void};
/** One button per filter; a press goes to its next value. */
export function ServerFilterBar({filters,rows,disabled,onChange}:BarProps){
 return <Focusable className="gd-server-filters" data-gd-server-filters>
  {KEYS.map(which=><GdButton key={which} className="gd-server-filter" data-gd-server-filter={which} aria-disabled={disabled||undefined}
   onClick={()=>{if(!disabled)onChange(next(filters,which,rows));}}>{label(filters,which,rows)}</GdButton>)}
 </Focusable>;
}

/** The line under a server's name. */
export function ServerFacts({row}:{row:any}){
 const state=fill(row),far=distance(row.ping),players=tr(`${row.players}/${row.max||'?'} joueurs`,`${row.players}/${row.max||'?'} players`);
 return <span className="gd-server-facts" data-gd-server-facts>
  {(row.mode_name||row.gametype)&&<span data-gd-mode={row.gametype||''}>{row.mode_name||row.gametype}</span>}
  {(row.map_name||row.map)&&<span data-gd-map={row.map||''}>{row.map_name||row.map}</span>}
  <span data-gd-fill={state}>{players}{state==='full'?tr(' · complet',' · full'):state==='empty'?tr(' · vide',' · empty'):''}</span>
  <span data-gd-ping={far}>{far==='unknown'?tr('ping inconnu','ping unknown'):`${row.ping} ms`}</span>
  {row.round>0&&<span data-gd-round={row.round}>{tr('manche','round')} {row.round}</span>}
  {row.hardcore&&<span data-gd-hardcore>hardcore</span>}
  {row.bots>0&&<span data-gd-bots={row.bots}>{row.bots} {row.bots>1?'bots':'bot'}</span>}
  {row.reason&&<span data-gd-locked={row.reason}>{whyOf(row)}</span>}
 </span>;
}

/** A server: the picture of its map when there is one, its name, what it says, its description. */
export function ServerRow({row,busy,picture}:{row:any;busy?:boolean;picture?:string}){
 return <span className="gd-server-row" data-gd-server-row>
  {typeof picture==='string'&&picture.startsWith('data:image/png;base64,')&&<img className="gd-server-map" data-gd-server-map={row.map||''} src={picture} alt=""/>}
  <span className="gd-server-text"><strong>{busy?tr('Lancement… ','Launching… '):''}{row.name}</strong><ServerFacts row={row}/>{row.description&&<span className="gd-server-note">{row.description}</span>}</span>
 </span>;
}

const PER_CALL=12,MAPS=48;
/** The maps of a list that have no picture yet, the most served first: forty-eight at most. */
export function mapsOf(rows:any[],known:Record<string,string>={}):string[]{
 const count=new Map<string,number>();
 for(const row of rows||[]){const code=String(row?.map||'');if(/^[a-z0-9_]{1,48}$/.test(code)&&!known?.[code])count.set(code,(count.get(code)||0)+1);}
 return [...count.entries()].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0])).slice(0,MAPS).map(x=>x[0]);
}

/** Asks the pictures of the list's maps, twelve a call; `show` receives every picture known so far after each answer. */
export async function askPictures(call:(method:string,args:any[])=>Promise<any>,pair:string,rows:any[],alive:()=>boolean,show:(pictures:Record<string,string>)=>void,known:Record<string,string>={}):Promise<void>{
 let all={...known};
 const wanted=mapsOf(rows,all);
 for(let at=0;at<wanted.length&&alive();at+=PER_CALL){
  let reply:any=null;
  try{reply=await call('get_community_map_pictures',[pair,wanted.slice(at,at+PER_CALL)]);}catch{return;}
  if(!alive()||reply?.ok!==true||!reply.images||typeof reply.images!=='object')return;
  const found=Object.entries(reply.images).filter(([,url])=>typeof url==='string'&&url.startsWith('data:image/png;base64,')&&url.length<200000);
  if(found.length){all={...all,...(Object.fromEntries(found) as Record<string,string>)};show(all);}
 }
}

/** What the list says of itself above the servers. */
/** What the backend adds about the whole list (a game whose servers may refuse the copy's key), after a space; a text only, bounded. */
export const noteOf=(listing:any):string=>typeof listing?.note==='string'&&listing.note?' '+listing.note.slice(0,240):'';
/** Why a row cannot be joined: the client's own words when the backend gives them (« Il faut DOOM2.WAD »), else the reason's. */
export function whyOf(row:any):string{return typeof row?.why==='string'&&row.why?row.why.slice(0,60):WHY[row?.reason]||tr('non rejoignable','not joinable');}
/** « : 2 serveurs rejoignables sur 132 ; les autres : 126 Il faut DOOM2.WAD, 4 autre version du client » — the reasons the
 * list really has, counted, instead of a sentence that guesses them. */
export function lockedOf(items:any[],total:number,joinable:number):string{
 const counts=new Map<string,number>();for(const row of Array.isArray(items)?items:[])if(row&&!row.compatible){const why=whyOf(row);counts.set(why,(counts.get(why)||0)+1);}
 const parts=[...counts].sort((a,b)=>b[1]-a[1]).slice(0,4).map(([why,n])=>`${n} ${why}`).join(', ');
 return tr(` : ${joinable} ${joinable>1?'serveurs rejoignables':'serveur rejoignable'} sur ${total}`,`: ${joinable} ${joinable>1?'joinable servers':'joinable server'} out of ${total}`)+(parts?tr(` ; les autres : ${parts}`,`; the others: ${parts}`):'');
}
export function shownOf(shown:number,total:number,joinable:number){
 if(!joinable)return tr('Aucun serveur ouvert dans la liste publique pour le moment.','No open server in the public list for the moment.');
 if(!total)return tr('Aucun serveur ne correspond à ces filtres.','No server matches these filters.');
 return shown<total?tr(`${shown} serveurs affichés sur ${total} : affiner les filtres pour voir les autres.`,`${shown} servers shown out of ${total}: narrow the filters to see the others.`):tr(`${total} ${total>1?'serveurs':'serveur'}.`,`${total} ${total>1?'servers':'server'}.`);
}
