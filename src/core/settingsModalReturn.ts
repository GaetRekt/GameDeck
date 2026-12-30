/** One pending return from a modal that makes Decky unmount the QAM panel. */
import type { SourceFormSession } from './sourceFormSession';
import { tr } from './i18n';
export type SettingsNavigation = { view: string; history: string[]; lastBackView: string };
type Owner = { read: () => SettingsNavigation; replace?: (view: string, from?: string) => void };
type Pending = { navigation: SettingsNavigation; label: string; expires: number; form?: SourceFormSession; removalOwner?: Owner; game?: any; menu?: string };
let owner: Owner | null = null;
let pending: Pending | null = null;
let focus: { view: string; label: string } | null = null;
let menuFocus = '';
let sourceForm: SourceFormSession | null = null;
let resumedForm: SourceFormSession | null = null;
let expiry: ReturnType<typeof setTimeout> | undefined;
let resumingRemoval: Pending | null = null;
let resumedGame: any = null;
export function consumeModalGame() { const game=resumedGame;resumedGame=null;return game; }
export function registerSourceForm(form: SourceFormSession) {
  sourceForm = form;
  return () => { if (sourceForm === form) sourceForm = null; };
}
export function consumeSourceForm() { const form=resumedForm; resumedForm=null; return form; }
function expire(item: Pending, delay: number) {
  clearTimeout(expiry);
  expiry=setTimeout(()=>{if(pending===item)pending=null;},delay);
}

export function registerSettingsNavigation(read: () => SettingsNavigation, replace?: (view: string, from?: string) => void) {
  const current = { read, replace }; owner = current;
  if (resumingRemoval?.navigation.view === read().view) resumingRemoval.removalOwner = current;
  resumingRemoval = null;
  return () => { if (owner === current) owner = null; };
}

/** A confirmation can unmount QAM before the asynchronous removal completes.
 * Keep cancellation on the game, and deliver success only to this game's owner. */
export function beginGameRemovalReturn(view: string, label=tr('Désinstaller','Uninstall'), game?: any): (removed: boolean) => boolean {
  const source = owner;
  if (!source || !view.startsWith('game:') || source.read().view !== view) return () => false;
  const navigation = source.read();
  const item: Pending = { navigation: {...navigation, history:[...navigation.history]}, label,
    expires:Date.now()+15*60*1000, removalOwner:source, game:game?.id===view.slice(5)?{...game}:undefined };
  pending=item; expire(item,15*60*1000);
  let finished=false;
  return removed => {
    if (finished) return false;
    finished=true;
    const active=owner===item.removalOwner && owner?.read().view===view ? owner : null;
    if (removed && pending===item) {
      item.navigation.view='library'; item.navigation.lastBackView=view; item.label='';item.game=undefined;
      if(item.navigation.history[item.navigation.history.length-1]==='library')item.navigation.history.pop();
    }
    if(pending===item){item.expires=Date.now()+5000;expire(item,5000);}
    if(active && pending===item){pending=null;clearTimeout(expiry);}
    if(removed && active?.replace)active.replace('library',view);
    return true;
  };
}

export function beginSettingsModalReturn(element?: Element | null): () => void {
  const source = owner;
  const scope = element?.closest('[data-gd-settings-page],[data-gd-source-page]');
  if (!source || !scope) return () => {};
  const navigation = source.read();
  const sourceView=navigation.view==='source-add'||navigation.view.startsWith('source:');
  if (!navigation.view.startsWith('settings:') && navigation.view!=='sources' && !(sourceView && sourceForm)) return () => {};
  const control = element?.closest('button,[role="button"]');
  const item: Pending = {
    navigation: { ...navigation, history: [...navigation.history] },
    label: String(control?.textContent || '').trim(), expires: Date.now() + 15 * 60 * 1000,
    form: sourceView ? sourceForm! : undefined,
  };
  pending = item;
  expire(item,15*60*1000);
  return () => {
    if (pending !== item) return;
    // If Decky kept the original panel mounted there is nothing to restore later.
    if (owner === source) { pending = null; clearTimeout(expiry); }
    else { item.expires = Date.now() + 5000; expire(item,5000); }
  };
}

/** A native menu opened from any panel page can also unmount the panel (catalogue filters
 * came back on GameDeck's home). Keep the page for one minute; the returned call drops it when the panel stayed. */
export function beginPanelMenuReturn(menu = ''): () => void {
  const source = owner;
  const navigation = source?.read();
  if (!source || !navigation || navigation.view === 'home' || pending) return () => {};
  const item: Pending = { navigation: { ...navigation, history: [...navigation.history] }, label: '', expires: Date.now() + 60000, menu };
  pending = item; expire(item, 60000);
  return () => { if (pending === item && owner === source) { pending = null; clearTimeout(expiry); } };
}

export function consumeSettingsNavigation(): SettingsNavigation | null {
  const item = pending; pending = null;
  clearTimeout(expiry); resumedForm=null;resumedGame=null;resumingRemoval=null;menuFocus='';
  if (!item || item.expires < Date.now()) return null;
  if(item.removalOwner)resumingRemoval=item;
  resumedGame=item.game||null;
  focus = { view: item.navigation.view, label: item.label };
  menuFocus = item.menu || '';
  resumedForm=item.form||null;
  return item.navigation;
}

export function consumeSettingsModalFocus(view: string) {
  const item = focus; focus = null;
  return item?.view === view ? item.label : '';
}

/** True once for the menu the resumed page was left from: that control takes the focus back, not the top of the page. */
export function consumePanelMenuFocus(menu: string) {
  if (!menu || menuFocus !== menu) return false;
  menuFocus = '';
  return true;
}
