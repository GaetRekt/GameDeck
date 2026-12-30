import { useLayoutEffect, useRef } from 'react';
import { tr } from './core/i18n';
import { routerHook } from '@decky/api';
import { sanitizeFrontendError } from './core/frontendError';
import { catalogByAppId, catalogSize } from './steamCatalog';
import { providerLabel } from './steamEnhancementLabels';
import { registerTelemetrySource } from './core/frontendTelemetry';
import { outsideGames } from './core/gameActivity';
import { registerWorker } from './core/backgroundWorkers';
import { tileBadgeMutationRelevant } from './steamTileBadgeMutations';
import { gx } from './core/gdLook';

type Handle = { remove: () => void };
const TILE_BADGE_GLOBAL='gamedeck-tile-badges-global';
const tileBadgeStatus={mounted:false,steamDocument:false,badges:0,lastError:''};
registerTelemetrySource('tile_badges',()=>({...tileBadgeStatus}));
export function getTileBadgeStatus(){return {...tileBadgeStatus};}

function TileBadgeGlobalBridge(){
  const realmRef=useRef<HTMLDivElement|null>(null);
  useLayoutEffect(()=>{
    const doc=realmRef.current?.ownerDocument||null;
    const win=doc?.defaultView||null;
    tileBadgeStatus.mounted=true;tileBadgeStatus.steamDocument=!!doc;tileBadgeStatus.lastError='';
    if(!doc||!win){tileBadgeStatus.lastError='Steam ownerDocument unavailable';console.warn('[GameDeck] tile badges: Steam ownerDocument unavailable');return()=>{tileBadgeStatus.mounted=false;tileBadgeStatus.steamDocument=false;};}
    let stopped=false,timer:any=null;
    const selectors='[data-appid],[data-app-id],[data-app-id-value]';
    const worker=registerWorker('tile-badges','front','marks the tiles of the library');
    const scan=()=>{
      if(stopped||!catalogSize())return;worker.ran();
      try{
        for(const el of Array.from(doc.querySelectorAll(selectors)) as HTMLElement[]){
          const raw=el.dataset.appid||el.getAttribute('data-app-id')||el.getAttribute('data-app-id-value')||'';
          const id=Number(raw);if(!id)continue;
          const g=catalogByAppId(id);
          const old=el.querySelector(':scope > .gamedeck-tile-badge') as HTMLElement|null;
          if(!g){old?.remove();continue;}
          const label=(g.update_available?'↑ ':'')+providerLabel(g);   // installed: Steam's tile already says it; no « ✓ » in the text
          const title=`${tr('Catalogue','Catalog')} · ${g.sources?.map((s:any)=>s.provider).join(' / ')}`;
          if(old){ // Steam may recycle a tile DOM node for another AppID.
            if(old.dataset.gamedeckBadgeFor!==String(id)||old.textContent!==label){old.dataset.gamedeckBadgeFor=String(id);old.textContent=label;old.title=title;}
            continue;
          }
          const b=doc.createElement('div');
          b.className='gamedeck-tile-badge';b.dataset.gamedeckBadgeFor=String(id);
          b.textContent=label;b.title=title;
          /* a badge: 16 px on a full-screen page */ Object.assign(b.style,{position:'absolute',right:'5px',bottom:'5px',zIndex:'12',padding:'2px 5px',borderRadius:'5px',fontSize:'16px',fontWeight:'700',lineHeight:'20px',background:`color-mix(in srgb,${gx.ink} 82%,transparent)`,color:gx.text,pointerEvents:'none',boxShadow:`0 1px 4px color-mix(in srgb,${gx.shade} 45%,transparent)`} as any);
          const pos=win.getComputedStyle(el).position;
          if(pos==='static'){
            el.dataset.gamedeckOldPosition=el.style.position||'';
            el.dataset.gamedeckPositionPatched='1';
            el.style.position='relative';
          }
          el.appendChild(b);
        }
        tileBadgeStatus.badges=doc.querySelectorAll('.gamedeck-tile-badge').length;
      }catch(e){const safe=sanitizeFrontendError(e);tileBadgeStatus.lastError=safe;console.warn('[GameDeck] tile badge scan',safe);}
    };
    // Steam's DOM keeps mutating under a running game; scan once when it ends instead.
    // The observer itself is off during the game (outsideGames): no record at all, one scan when it ends.
    const schedule=()=>{if(worker.held(doc))return;if(timer)return;timer=win.setTimeout(()=>{timer=null;scan()},250)};
    const Obs=(win as any).MutationObserver||MutationObserver;
    const obs=new Obs((records:MutationRecord[])=>{if(tileBadgeMutationRelevant(records,selectors))schedule();});
    const offGame=outsideGames(()=>{obs.observe(doc.getElementById('root')||doc.documentElement||doc.body,{childList:true,subtree:true,attributes:true,attributeFilter:['data-appid','data-app-id','data-app-id-value']});return()=>obs.disconnect();},schedule);
    const onCatalog=()=>{doc.querySelectorAll('.gamedeck-tile-badge').forEach(x=>x.remove());scan();};
    win.addEventListener('gamedeck-catalog-changed',onCatalog);
    if(window!==win)window.addEventListener('gamedeck-catalog-changed',onCatalog);
    scan();
    return()=>{
      stopped=true;worker.stop();win.clearTimeout(timer);obs.disconnect();offGame();
      win.removeEventListener('gamedeck-catalog-changed',onCatalog);if(window!==win)window.removeEventListener('gamedeck-catalog-changed',onCatalog);
      doc.querySelectorAll('.gamedeck-tile-badge').forEach(x=>x.remove());
      doc.querySelectorAll('[data-gamedeck-position-patched="1"]').forEach((x:any)=>{x.style.position=x.dataset.gamedeckOldPosition||'';delete x.dataset.gamedeckPositionPatched;delete x.dataset.gamedeckOldPosition;});
      tileBadgeStatus.mounted=false;tileBadgeStatus.steamDocument=false;tileBadgeStatus.badges=0;
    };
  },[]);
  return <div ref={realmRef} data-gamedeck-tile-realm="1" style={{position:'fixed',left:-10000,top:-10000,width:1,height:1,opacity:0,pointerEvents:'none'}}/>;
}

export function applyTileBadges(): Handle {
  try{routerHook.removeGlobalComponent(TILE_BADGE_GLOBAL);}catch{}
  try{routerHook.addGlobalComponent(TILE_BADGE_GLOBAL,TileBadgeGlobalBridge);}catch(e){const safe=sanitizeFrontendError(e);tileBadgeStatus.lastError=safe;console.warn('[GameDeck] tile badge bridge registration',safe);}
  return{remove:()=>{try{routerHook.removeGlobalComponent(TILE_BADGE_GLOBAL);}catch{}}};
}
