/** Give the controller focus back to what opened a dialog or Steam's web browser.
 *
 * Seen on Steam Deck hardware (DeckyHub notes): a modal closed from code, or the return
 * from Steam's browser, can leave Steam's gamepad focus on nothing, or on a hidden panel:
 * the D-pad then does nothing until the screen is touched. The control that had the focus
 * is remembered when the dialog opens and, ~300 ms after it closed, gets the focus back,
 * for modal closes ONLY when the focus is really lost. A focus that Steam, the user or GameDeck code
 * already placed on a visible control is never moved (no fight with intentional hand-offs,
 * no polling, one timer per close).
 * Explicit return from the web restores its opener even if Steam selects its default
 * header, unless a new controller, keyboard or pointer action cancels that return.
 * (Idea seen in DeckyHub, GPL-3.0; this is an independent implementation.)
 */
import { isValidElement, useEffect, type ReactElement, type ReactNode } from 'react';
import { getGamepadNavigationTrees, Navigation, Router, showModal } from '@decky/ui';
import { takeVerifiedSteamFocus } from './steamFocus';
import { steamWindowInFront } from './steamWindowFront';
import { beginSettingsModalReturn } from './settingsModalReturn';
import { navigateSteamWebReady } from './steamWebReady';
import { onCapture } from './inputBus';

export const FOCUS_RETURN_DELAY_MS = 300;
const CONTROL = 'button,[role="button"],a[href],input,select,textarea,[tabindex],.Focusable,[data-focusable]';
const MAX_LABEL = 120;

export type FocusMark = { el: HTMLElement; doc: Document; label: string; path: HTMLElement[]; ownedStop?: string };

function documents(extra?: Document | null): Document[] {
  const docs: Document[] = [];
  const add = (d: any) => { if (d && typeof d.querySelectorAll === 'function' && !docs.includes(d)) docs.push(d); };
  add(extra);
  try {
    for (const t of getGamepadNavigationTrees() || []) {
      const root: any = (t as any)?.m_Root || (t as any)?.Root;
      add((root?.m_element || root?.Element)?.ownerDocument);
    }
  } catch { /* no Steam navigation trees (tests, old Decky) */ }
  try { add(typeof document !== 'undefined' ? document : null); } catch {}
  return docs;
}

export function shownElement(el: Element | null | undefined): el is HTMLElement {
  if (!el || !(el as HTMLElement).isConnected) return false;
  try {
    const anyEl: any = el;
    if (typeof anyEl.checkVisibility === 'function' && !anyEl.checkVisibility()) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  } catch { return false; }
}

function usable(el: Element | null | undefined, doc: Document): el is HTMLElement {
  return !!el && el !== doc.body && el !== doc.documentElement && shownElement(el);
}

/** The control that visibly holds the controller focus in ``doc``, if any. */
export function focusedIn(doc: Document): HTMLElement | null {
  try {
    const marked = Array.from(doc.querySelectorAll<HTMLElement>('.gpfocus')).filter(shownElement);
    if (marked.length) return marked[marked.length - 1];
  } catch {}
  const active = doc.activeElement;
  return usable(active, doc) ? active : null;
}

/** Remember the control that has the focus now (``hint``: the clicked control, if known). */
export function markFocus(hint?: Element | null): FocusMark | null {
  let el: HTMLElement | null = null;
  const given = hint && (hint as HTMLElement).isConnected ? (hint as HTMLElement) : null;
  // A document's body is no control: ``document.activeElement`` read from the plugin's own window (not the one Steam draws
  // the Catalogue in) is that body, and taken as the opener it hid the tile from the search below.
  const hinted = given && given !== given.ownerDocument?.body && given !== given.ownerDocument?.documentElement ? given : null;
  // An explicit currentTarget identifies the opener in the actual Steam DOM realm.
  if(hinted)el=(hinted.closest(CONTROL) as HTMLElement|null)||hinted;
  const available = el ? [] : documents(hinted?.ownerDocument);
  // Steam keeps a visible .gpfocus in its background window when QAM opens.
  // Navigation-tree order is not window activation order, especially at startup.
  const active = available.filter(doc => steamWindowInFront(doc));
  for (const doc of [...active, ...available.filter(doc => !active.includes(doc))]) {
    const f = focusedIn(doc);
    if (f) { el = f; break; }
  }
  if (!el && hinted) el = (hinted.closest(CONTROL) as HTMLElement | null) || hinted;
  if (!el) return null;
  const path: HTMLElement[] = [];
  for (let p = el.parentElement; p && path.length < 5 && p !== el.ownerDocument.body; p = p.parentElement) path.push(p);
  return { el, doc: el.ownerDocument, label: String(el.textContent || '').trim().slice(0, MAX_LABEL), path, ownedStop:el.getAttribute('data-gd-native-stop')||undefined };
}

/** True when nothing visible holds the controller focus. */
export function focusLost(doc: Document): boolean {
  return !focusedIn(doc);
}

/** The remembered control, or the same control re-created by React next to it. */
function resolveMark(mark: FocusMark): HTMLElement | null {
  if (shownElement(mark.el)) return mark.el;
  if(mark.ownedStop){
    const replacement=Array.from(mark.doc.querySelectorAll<HTMLElement>('[data-gd-native-stop]')).find(el=>el.getAttribute('data-gd-native-stop')===mark.ownedStop&&shownElement(el));
    if(replacement)return replacement;
  }
  if (!mark.label) return null;
  const scope = mark.path.find((p) => p.isConnected);
  if (!scope) return null;
  try {
    for (const el of Array.from(scope.querySelectorAll<HTMLElement>(CONTROL))) {
      if (shownElement(el) && String(el.textContent || '').trim().slice(0, MAX_LABEL) === mark.label) return el;
    }
  } catch {}
  return null;
}

/** A returned Steam route can precede its owned React buttons by more than 300 ms.
 * Observe only this explicit return, for at most 3 s; input/route/window changes win. */
let stopWebRemount:(()=>void)|null=null,webReturnGeneration=0;
let stopWebHistory:(()=>void)|null=null;   // The history watch of a web page opened from GameDeck, stopped at unload too
export function cancelPendingWebFocusRemount(){webReturnGeneration++;stopWebRemount?.();stopWebHistory?.();stopWebHistory=null;}
function waitOwnedWebFocus(mark:FocusMark|null,fallback:FocusMark|null,active:()=>boolean) {
  const owned=mark?.ownedStop?mark:fallback?.ownedStop?fallback:null;
  if(!owned)return;
  const doc=owned.doc,win=doc.defaultView,Mutation=win?.MutationObserver;
  if(!win||!Mutation||!doc.body)return;
  stopWebRemount?.();
  let stopped=false,frame=0,timer:ReturnType<typeof setTimeout>,off=()=>{};
  const finish=()=>{
    if(stopped)return;stopped=true;observer.disconnect();clearTimeout(timer);
    if(stopWebRemount===finish)stopWebRemount=null;
    if(frame)win.cancelAnimationFrame(frame);
    off();
    win.removeEventListener('focus',schedule);
  };
  const attempt=()=>{
    if(stopped)return;
    if(!active()){finish();return;}
    if(!steamWindowInFront(doc))return;
    const target=resolveMark(owned);
    if(target&&takeVerifiedSteamFocus(target)){
      console.debug('[GameDeck] web focus remount','accepted');finish();
    }
  };
  const schedule=()=>{if(!stopped&&!frame)frame=win.requestAnimationFrame(()=>{frame=0;attempt();});};
  const observer=new Mutation(schedule);stopWebRemount=finish;
  observer.observe(doc.body,{subtree:true,childList:true});
  off=onCapture(doc,['vgp_onbuttondown','keydown','pointerdown'],finish,'focusReturn');
  win.addEventListener('focus',schedule);
  timer=setTimeout(finish,3000);schedule();
}

/** Once, after ``delay``: focus the remembered control again if the focus is lost.
 * ``fallback``: the control that opened the menu/dialog the first one was in (a menu item
 * that opened a dialog no longer exists when the dialog closes). */
export function returnFocus(mark: FocusMark | null, delay = FOCUS_RETURN_DELAY_MS, fallback: FocusMark | null = null, explicitWebReturn = false, active:()=>boolean = ()=>true): void {
  if (!mark && !fallback) return;
  const doc=(mark||fallback)!.doc;let interrupted=false;
  const cancel=(event?:Event)=>{interrupted=true;if(explicitWebReturn)console.debug('[GameDeck] web focus interrupted',event?.type||'unknown');};
  const off=explicitWebReturn?onCapture(doc,['vgp_onbuttondown','keydown','pointerdown'],cancel,'focusReturn'):()=>{};
  setTimeout(() => {
    off();
    try {
      if(interrupted||(explicitWebReturn&&!active())||(!explicitWebReturn&&!focusLost(doc))){if(explicitWebReturn)console.debug('[GameDeck] web focus restore','interrupted');return;}
      const target = (mark && resolveMark(mark)) || (fallback && fallback !== mark && fallback.doc === doc ? resolveMark(fallback) : null);
      const visibleWindow=!explicitWebReturn||steamWindowInFront(doc);
      const accepted=target&&visibleWindow?takeVerifiedSteamFocus(target):false;
      if(explicitWebReturn)console.debug('[GameDeck] web focus restore',{target:!!target,accepted,originalConnected:!!mark?.el.isConnected,originalShown:shownElement(mark?.el)});
      if(explicitWebReturn&&!accepted)waitOwnedWebFocus(mark,fallback,active);
    } catch { /* focus return is best effort */ }
  }, Math.max(0, delay));
}

let lastOpener: FocusMark | null = null;

/** Remember the control that opens a menu (``hint``: its anchor / event target). */
export function rememberOpener(hint?: Element | null): void {
  const mark = markFocus(hint);
  if (mark) lastOpener = mark;
}

/** One-shot restore bound to a mark (several close signals, one restore). */
export function focusReturner(hint?: Element | null, explicitWebReturn = false, active:()=>boolean = ()=>true): () => void {
  const fallback = lastOpener;
  const mark = markFocus(hint);
  if (mark) lastOpener = mark;
  if(explicitWebReturn)console.debug('[GameDeck] web focus mark',{hint:!!hint,mark:!!mark,ownedStop:!!mark?.ownedStop,hintDocument:!!hint&&mark?.doc===hint.ownerDocument});
  let used = false;
  return () => { if (used) return; used = true; returnFocus(mark, FOCUS_RETURN_DELAY_MS, fallback, explicitWebReturn, active); };
}

function FocusReturnHost(props: any) {
  const { __gdModal, __gdBack, ...injected } = props;
  useEffect(() => () => { __gdBack?.(); }, []);
  // Same component, same props + what Steam injects (closeModal): React keeps its state.
  const Modal = (__gdModal as ReactElement).type as any;
  return <Modal {...injected} />;
}

/** showModal() that gives the focus back to the opener once the modal is gone.
 * The modal's own props stay visible on the element Steam receives. */
export function showModalWithFocusReturn(modal: ReactNode, hint?: Element | null) {
  const finishSettings = beginSettingsModalReturn(markFocus(hint)?.el);
  const restore = focusReturner(hint);
  const back = () => { finishSettings(); restore(); };
  const element = isValidElement(modal)
    ? <FocusReturnHost {...(modal.props as any)} __gdModal={modal} __gdBack={back} />
    : modal;
  try { return showModal(element, undefined, { strTitle: 'Decky Dialog', bHideMainWindowForPopouts: false, fnOnClose: back } as any); }
  catch (error) { finishSettings(); throw error; }
}

/** Steam's web browser, then the focus back on the page that opened it. */
export function openExternalWebWithFocusReturn(url: string, hint?: Element | null): void {
  const main: any = (Router as any)?.WindowStore?.GamepadUIMainWindowInstance;
  const history: any = main?.m_history;
  const path = history?.location?.pathname;
  const generation=webReturnGeneration;
  const back=focusReturner(hint,true,()=>generation===webReturnGeneration&&(!path||history?.location?.pathname===path));
  const steam=(()=>{try{return ['store.steampowered.com','steamcommunity.com'].includes(new URL(url).hostname);}catch{return false;}})();
  let cancelPending=()=>{};
  const navigate=()=>steam&&typeof Navigation.NavigateToSteamWeb==='function'
    ?navigateSteamWebReady(main,()=>Navigation.NavigateToSteamWeb(url),()=>!path||history?.location?.pathname===path,()=>cancelPending(),url)
    :Navigation.NavigateToExternalWeb(url);
  if (!path || typeof history?.listen !== 'function'){navigate();return;}
  let stop: any = null;
  const timer = setTimeout(() => { try { stop?.(); } catch {} stop = null; }, 30 * 60 * 1000);
  cancelPending=()=>{try{stop?.();}catch{}stop=null;clearTimeout(timer);};stopWebHistory=cancelPending;
  try {
    let left=false;
    stop = history.listen((value: any) => {
      const location=value?.location||value;
      if(location?.pathname!==path){left=true;console.debug('[GameDeck] web focus history','left');return;}
      if(!left)return;
      console.debug('[GameDeck] web focus history','returned');
      try { stop?.(); } catch {}
      stop = null; clearTimeout(timer);
      back();
    });
  } catch { clearTimeout(timer); }
  navigate();
}
