/** One explicit navigation intent, consumed by the destination Store only. */
let pending:{view:string;selector:string;at:number}|null=null;
let tab:{view:string;at:number}|null=null;
export function requestStoreContentFocus(view:string,selector:string) {
  pending={view,selector,at:Date.now()};tab=null;
}
export function consumeStoreContentFocus(view:string) {
  const next=pending;pending=null;
  return next?.view===view && Date.now()-next.at<15000?next.selector:null;
}

/** Tab changes need an explicit handoff: Steam may ignore preferredFocus at bootstrap. */
export function requestStoreTabFocus(view:string) {tab={view,at:Date.now()};pending=null;}
export function consumeStoreTabFocus(view:string) {
  const next=tab;tab=null;
  return next?.view===view && Date.now()-next.at<15000;
}

/** An explicit entry into the Catalogue (its menu entry, the Quick Access menu, a notification's route) lands on the first game of
 * a rubric of games (« Sélection », « Tous les jeux »), and on the rail's line of the other rubrics. Steam's mount gave the focus to
 * the first line, « Sélection », while another rubric was open beside it — and the first A changed the rubric. A row of
 * Téléchargements asked by the same entry (focusTransferRow) keeps its place. */
const GAME_VIEWS=['catalog-discovery','catalog-alternative'];
let arrival:{view:string;at:number;left:boolean}|null=null;
/** 'first': the rubric opens on its first game; 'left': on the game the player had left; null: nobody asked. */
export function consumeStoreArrival(view:string):'first'|'left'|null {
  const next=arrival;arrival=null;
  return next?.view===view && Date.now()-next.at<15000?next.left?'left':'first':null;
}
const RAIL_VIEWS=['catalog-discovery','catalog-alternative','downloads','community-launchers'];
/** `inside`: LB / RB pressed on a game (or in the tools, on a row of Téléchargements). Any rubric then opens with the focus in it, on
 * what the player had left there, else on its first game — never back on the rail, as in Découvrir. */
export function requestStoreArrivalFocus(view:string,left=false,inside=false) {
  const now=Date.now();
  if(!RAIL_VIEWS.includes(view))return;
  if(!inside&&pending&&pending.view===view&&now-pending.at<15000)return;
  if(inside||GAME_VIEWS.includes(view)){arrival={view,at:now,left};tab=null;if(inside)pending=null;return;}
  tab={view,at:now};
}

/** Programmatic transfer routes still need one safe, destination-owned focus target. */
const SETTINGS_SUBVIEWS=['storage','catalog','qbit','dependencies','provider-registry','plugin-update','logs','onboarding'];
export function prepareStoreNavigationFocus(view:string,from?:string) {
  if(from&&(view==='settings'||view.startsWith('settings:'))&&SETTINGS_SUBVIEWS.includes(from)){   // « Général » is « settings » in the Store
    requestStoreContentFocus(view,'[data-gd-settings-open="'+from+'"]');return;
  }
  if(SETTINGS_SUBVIEWS.includes(view)){
    requestStoreContentFocus(view,['logs','dependencies','catalog'].includes(view)?'[data-gd-subview-entry]':'[data-gd-subview-entry],button:not([disabled]),[tabindex="0"]');return;
  }
  if(!['downloads'].includes(view)&&!view.startsWith('torrent:'))return;
  const now=Date.now();
  if((pending?.view===view&&now-pending.at<15000)||(tab?.view===view&&now-tab.at<15000))return;
  if(view==='downloads'&&from?.startsWith('torrent:')&&/^[A-Za-z0-9:_-]{1,180}$/.test(from.slice(8))){
    requestStoreContentFocus(view,'[data-gd-download-id="'+from.slice(8)+'"]');return;
  }
  if(view.startsWith('torrent:'))requestStoreContentFocus(view,'[data-gd-transfer-entry]');
  else requestStoreTabFocus(view);
}

/** « Voir le téléchargement » on a game's sheet gives its row of Téléchargements the focus, not the rubric. */
export function focusTransferRow(id:unknown):void{
  const raw=String(id||'');if(/^[A-Za-z0-9:_-]{1,180}$/.test(raw))requestStoreContentFocus('downloads','[data-gd-download-id="'+raw+'"]');
}
