/** One memory-only Store session. Explicit entry resets it; Steam Back does not. */
let serial = -1;
let view = 'catalog-discovery';
let resumedView:string|null=null;
/** Downloads left with nothing in it (its last transfer ended): coming back to the Catalogue from elsewhere (the dock,
 * Steam's Back) lands on the main rubric, focused there, not on an empty page whose only wide button opens a file chooser.
 * With transfers still listed, Downloads is where the player comes back to. */
export const MAIN_STORE_VIEW = 'catalog-discovery';
let downloadsEmpty = false;
export function noteDownloadsEmpty(empty: boolean): void { downloadsEmpty = !!empty; }
export function resumeStoreSession(nextSerial:number, requestedView:string, reset:()=>void, arrive:(view:string,left?:boolean)=>void=()=>{}):string {
  if (serial !== nextSerial) {
    serial = nextSerial;view = requestedView;resumedView=null;reset();
  } else if (view === 'downloads' && downloadsEmpty) { view = MAIN_STORE_VIEW; resumedView = null; arrive(view); }
  else { resumedView=view;if(view==='catalog-discovery'||view==='catalog-alternative')arrive(view,true); }   // the home's « Catalogue » opens the session again: on a game, never on the rail
  return view;
}
export function rememberStoreSessionView(nextView:string):void {
  if (serial >= 0) view = nextView;
}
export function consumeStoreSessionResume(destination:string):boolean {
  if(resumedView!==destination)return false;
  resumedView=null;return true;
}
