import { rememberStoreSessionView } from './storeSessionState';
import {STORE_PANEL_VIEWPORT_CSS, usesStorePanelViewport, usesStoreShelfViewport, useStorePanelVisibility} from './storePanelViewport';
import { MANAGED_LIBRARY_VIEWPORT_CSS } from './managedLibraryViewportStyles';
import { consumeStoreArrival, consumeStoreContentFocus, consumeStoreTabFocus, requestStoreArrivalFocus, requestStoreTabFocus } from './storeEntryFocus';
import { firstControl, useFocusHandoff } from './focusHandoff'; import { focusedIn } from './focusReturn';
import { steamWindowInFront } from './steamWindowFront'; import { takeSteamFocus, takeVerifiedSteamFocus } from './steamFocus';
import { onCapture } from './inputBus';
import { useEffect, useLayoutEffect, useRef, type MutableRefObject, type ReactNode } from 'react';
import { Focusable } from '@decky/ui';
import { StoreTabs } from './storeTabs';
import { nextStoreTab } from './storeNavigation';
import { StoreHeaderClearance } from './storeHeaderClearance';
import { StorePagesProvider } from './storePage';
import { storeTopStop } from './storeTopStop';
import { railBackOf } from './storeRailBack';
import { InstalledMomentBar } from './storeDownloads';
import { CX_RAIL_FOCUS_OPEN_MS, CX_RAIL_HOLD_MS, cxPageWidth, type CxPageNature } from '../ui/gd';

/** The tile the player had left (`left`), else the first control of the rubric's own content takes the focus; false when it has none yet. */
export function enterStoreContent(page:Element|null|undefined,focus:(el:HTMLElement|null)=>boolean=takeSteamFocus,left:HTMLElement|null=null):boolean{
  const content=page?.querySelector('[data-gd-store-page-content]');
  // The « installed » moment sits over the page: the player meets it first, as the eye does; then the games, never the tools over them
  const moment=firstControl(page?.parentElement?.querySelector?.('[data-gd-installed-moment]'));
  const target=moment??(left&&left.isConnected&&content?.contains(left)?left:null)??firstControl(content?.querySelector('[data-gd-store-tile]'))??firstControl(content);
  return !!target&&focus(target);
}

/** How long after LB / RB the rubric's page is drawn: two frames, so that its line is seen under the focus first. */
export const STEP_DRAWN_MS=40;
/** The tile the player was on in each rubric, for the Catalogue opened again from the home. */
const leftIn=new Map<string,{id:string;shelf:string}>();
/** The game found again stands whole in its row: Steam's own scroll to it stopped half-way when the rest of the row was drawn. */
const wholeInRow=(el:HTMLElement)=>{
  const row=el.closest?.('[data-gd-grid]')?.getBoundingClientRect(),at=row&&el.getBoundingClientRect();
  if(row&&at&&(at.right>row.right+1||at.left<row.left-1))el.scrollIntoView({block:'nearest',inline:'nearest'});
};
/** The Catalogue has just been opened on its games: `tile` takes the focus once it is there (the games' answer may take a few seconds),
 * and again while Steam, ending its own opening of the page, gives it back to the rail — until it has kept it half a second. Five
 * seconds and twelve tries at most, and never after a press: the player goes where they want. Returns how to stop. */
export function arriveOn(doc:Document|null|undefined,tile:()=>HTMLElement|null):()=>void{
  const from=Date.now();let timer:any=null,over=false,tries=0,held=0;
  let off:()=>void=()=>{};
  const stop=()=>{if(over)return;over=true;clearTimeout(timer);off();};
  off=onCapture(doc,['vgp_onbuttondown','keydown','pointerdown'],(event:any)=>{if(!event?.detail?.is_repeat)stop();},'storeShell');
  const look=()=>{
    const now=Date.now(),el=doc&&steamWindowInFront(doc)?tile():null,on=el&&focusedIn(doc!);
    if(now-from>5000||tries>12){stop();return;}
    if(el&&on&&(on===el||el.contains(on))){held=held||now;if(now-held>500){wholeInRow(el);stop();return;}}
    else if(held&&on&&(on as HTMLElement).closest?.('[data-gd-store-tile]')){stop();return;}   // on another game already: the player's
    else if(el){held=0;tries++;takeVerifiedSteamFocus(el);}
    timer=setTimeout(look,60);
  };
  timer=setTimeout(look,60);
  return stop;
}

/** How wide a rubric's content may be, by its nature (the kit's width tokens, cxPageWidth): the Selection and « Tous les jeux »
 * are the store's front (the whole width); the clients are a page of tiles (gallery); Downloads and its transfers are
 * lists of lines (settings). */
export function storePageNature(view: string): CxPageNature {
  if (view === 'catalog-discovery' || view === 'catalog-alternative') return 'full';
  if (view === 'downloads' || view === 'operations' || view.startsWith('torrent:')) return 'settings';
  return 'gallery';
}

export function StoreShell({view,setView,selectedTab,children,railBack=false,onBack,step}:{view:string;setView:(view:string)=>void;selectedTab:number;children:ReactNode;railBack?:boolean;onBack?:()=>void;
  /** LB / RB, for the frame that hears them */ step?:MutableRefObject<((direction:number)=>void)|null>}) {
  const page=useRef<HTMLDivElement>(null),sidebar=useRef<HTMLElement>(null),handoff=useFocusHandoff(sample=>{if(page.current)page.current.dataset.gdFocusHandoff=JSON.stringify({view,...sample});});
  const panelViewport=usesStorePanelViewport(view,selectedTab),boundedViewport=panelViewport||usesStoreShelfViewport(view),visibility=useStorePanelVisibility(page,boundedViewport,view);
  // The rail (CxRail): the line the player is on, the rubric it opens once the focus stays there, whether the player is in
  // the content (a ← from it lands on the open rubric's line, never on another one that would then open)
  const viewNow=useRef(view),railLine=useRef(''),fromRail=useRef(''),inContent=useRef(false),soon=useRef<any>(null),main=useRef<HTMLDivElement>(null),openedAt=useRef(0),drawn=useRef(false),lastTile=useRef<HTMLElement|null>(null),aim=useRef(''),stepped=useRef(''),arriving=useRef(null as null|(()=>void));
  viewNow.current=view;
  const lineOf=(id:string)=>(id?sidebar.current?.querySelector(`[data-cx-rubric="${id}"]`) as HTMLElement|null:null);
  // A focus that comes into the content: the player went in — unless a rubric the rail just opened drew a control that took
  // it by itself while the player is still on the rail (CX_RAIL_HOLD_MS): that focus goes back to their line at once.
  useEffect(()=>{
    const el=main.current;
    if(!el)return()=>clearTimeout(soon.current);
    const look=(event:Event)=>{
      if(!el.contains(event.target as Node|null))return;
      if(!inContent.current&&Date.now()-openedAt.current<CX_RAIL_HOLD_MS){queueMicrotask(()=>{const line=lineOf(railLine.current||viewNow.current);if(line&&!inContent.current)takeSteamFocus(line,true);});return;}
      inContent.current=true;stepped.current='';
      const tile=(event.target as HTMLElement|null)?.closest?.<HTMLElement>('[data-gd-store-tile]');
      if(tile){lastTile.current=tile;leftIn.set(viewNow.current,{id:tile.dataset?.gdStoreGameId||'',shelf:tile.closest('[data-gd-discovery-shelf]')?.getAttribute('data-gd-discovery-shelf')||''});}
    };
    const release=onCapture(el,['vgp_onfocus','focusin'],look,'storeShell');
    return()=>{release();clearTimeout(soon.current);arriving.current?.();};
  },[]);
  useLayoutEffect(()=>{
    const tab=consumeStoreTabFocus(view),selector=consumeStoreContentFocus(view);arriving.current?.();arriving.current=null;
    const arrived=consumeStoreArrival(view);
    if(arrived&&!selector){
      if(arrived==='first')leftIn.delete(view);
      const doc=page.current?.ownerDocument,from=Date.now(),was=leftIn.get(view);
      const tile=()=>{const content=page.current?.querySelector('[data-gd-store-page-content]');
        const left=was&&content?.querySelector<HTMLElement>(`${was.shelf?`[data-gd-discovery-shelf="${was.shelf}"] `:''}[data-gd-store-game-id="${was.id.replace(/["\\]/g,'')}"]`);
        const game=left||(was&&Date.now()-from<1200?null:firstControl(content?.querySelector('[data-gd-store-tile]')));
        if(game||usesStoreShelfViewport(view)||!stepped.current)return game;
        // LB / RB into Téléchargements: a transfer or « Parcourir le Catalogue », once its rows are read; into the clients: their first control
        return content?.querySelector('[data-gd-downloads-ready="false"]')?null:firstControl(content?.querySelector('[data-gd-download-id], [data-gd-download-empty-action]')||content);};
      if((arrived==='first'||stepped.current===view)&&!tile())handoff(()=>viewNow.current!==view||tile()?null:lineOf(view));
      arriving.current=arriveOn(doc,tile);
      drawn.current=true;return;
    }
    // a rubric the rail opened keeps the focus on the line the player is on now (they may have gone on down the rail)
    const railTarget=fromRail.current===view&&railLine.current?railLine.current:view;fromRail.current='';
    if(tab||selector||panelViewport)handoff(()=>{
      if(page.current&&!steamWindowInFront(page.current.ownerDocument))return null;
      // Downloads still loading: wait for its rows — its first control is then a transfer, the moment that ends one, or
      // « Parcourir le Catalogue », never « Depuis un fichier… » under them
      if(!tab&&(selector&&!page.current?.querySelector(selector)||!selector)&&page.current?.querySelector('[data-gd-downloads-ready="false"]'))return null;
      const downloads=page.current?.querySelector('[data-gd-installed-moment], [data-gd-download-id], [data-gd-download-empty-action]');
      if(tab)return lineOf(railTarget)||firstControl(sidebar.current?.querySelector('[aria-current="page"]'));
      const asked=selector?page.current?.querySelector<HTMLElement>(selector):null;
      return asked?.matches?.('input')?asked:firstControl(selector?(asked||downloads):downloads||page.current);
    });
    // A page changed by itself (« Rechercher » from a tile, a game opened from Downloads): the frame stays, so nothing draws a
    // first focus for the new page — the focus stays where it is on the rail, else goes to the open rubric
    else if(drawn.current)handoff(()=>{
      const el=page.current?.ownerDocument?focusedIn(page.current.ownerDocument):null,layout=page.current?.closest('[data-gd-store-layout]');
      return el&&layout?.contains(el)?el as HTMLElement:lineOf(view);
    });
    drawn.current=true;
  },[view,panelViewport]);
  useLayoutEffect(() => { rememberStoreSessionView(view); }, [view]);
  // A on the rubric already shown goes into its content. Until then it did nothing, and only « right » entered
  // the list — which nothing said.
  const changeTab=(next:string)=>{clearTimeout(soon.current);aim.current='';if(next===viewNow.current){enterRubric();return;}fromRail.current=next;openedAt.current=Date.now();requestStoreTabFocus(next);setView(next);};
  // LB / RB in the content: the rubric opens with the focus in it, as in Découvrir (`stepped`: pressed again before its page is there).
  // On the rail: the rubric's line takes the focus at the press, its page is drawn a moment later — drawn first, the page held the focus
  // back a tenth of a second. Pressed again meanwhile: from the line, not from the page still shown.
  if(step)step.current=(direction)=>{
    const from=aim.current||view,next=nextStoreTab(from,direction,selectedTab),line=lineOf(next);
    if(next===from)return;
    const on=page.current?.ownerDocument?focusedIn(page.current.ownerDocument):null;
    if(stepped.current||(on?!!main.current?.contains(on):inContent.current)){clearTimeout(soon.current);aim.current=railLine.current=fromRail.current='';openedAt.current=0;stepped.current=next;requestStoreArrivalFocus(next,true,true);setView(next);return;}
    inContent.current=false;railLine.current=aim.current=next;
    const seen=!!line&&takeSteamFocus(line);clearTimeout(soon.current);
    if(seen)soon.current=setTimeout(()=>changeTab(next),STEP_DRAWN_MS);else changeTab(next);
  };
  const enterRubric=()=>{clearTimeout(soon.current);stepped.current='';railLine.current='';openedAt.current=0;inContent.current=true;enterStoreContent(page.current,takeSteamFocus,lastTile.current);};
  // A line of the rail takes the focus: its rubric opens after CX_RAIL_FOCUS_OPEN_MS (holding ▼ runs down the rail without
  // drawing every rubric). Coming from the content, the focus goes to the open rubric's line instead — Steam's ← picks the
  // nearest line, and the next A or the wait would have changed the rubric.
  const focusLine=(id:string,line:string)=>{
    if(aim.current&&aim.current===id){railLine.current=line;return;}   // LB / RB brought it here: its page is on its way
    aim.current='';clearTimeout(soon.current);
    const was=inContent.current;inContent.current=false;railLine.current=line;
    if(was&&id&&id!==viewNow.current){const open=lineOf(viewNow.current);if(open&&takeSteamFocus(open,true)){railLine.current=viewNow.current;return;}}
    if(id&&id!==viewNow.current)soon.current=setTimeout(()=>changeTab(id),CX_RAIL_FOCUS_OPEN_MS);
  };
  const tiles=usesStoreShelfViewport(view);
  return <Focusable data-gd-store-layout data-gd-store-panel-layout={boundedViewport||undefined} data-gd-library-layout={view==='library-manager'||undefined} flow-children="row">
    {view==='library-manager'&&<style>{MANAGED_LIBRARY_VIEWPORT_CSS}</style>}
    {boundedViewport&&<style>{STORE_PANEL_VIEWPORT_CSS}</style>}
    <aside ref={sidebar} data-gd-store-sidebar><StoreTabs view={view} setView={changeTab} selectedTab={selectedTab} onFocusLine={focusLine} onEnter={enterRubric}/></aside>
    <Focusable ref={main} data-gd-store-main data-gd-rail-back={railBack||undefined} role="main" flow-children="column" onButtonDown={storeTopStop} onCancelButton={railBack?railBackOf(()=>sidebar.current,onBack,takeSteamFocus):undefined}>
      <StoreHeaderClearance/>
      {/* Outside the page's scroller: a moment that comes while the player is down a list stays in sight */}
      {view!=='downloads'&&<InstalledMomentBar/>}
      <div key={view} ref={page} data-gd-store-page data-gd-store-tiles={tiles||undefined} {...visibility}><div data-gd-store-page-content data-gd-page-nature={storePageNature(view)} style={{display:'flow-root',minWidth:0,maxWidth:cxPageWidth(storePageNature(view))}}>
        <StorePagesProvider page={page} view={view}>{children}</StorePagesProvider></div></div>
    </Focusable>
  </Focusable>;
}
