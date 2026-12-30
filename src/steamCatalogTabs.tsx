import React, { cloneElement, isValidElement } from 'react';
import { routerHook } from '@decky/api';
import { afterPatch, findInReactTree, gamepadTabbedPageClasses } from '@decky/ui';
import { catalogByAppId, getCatalogRows, type CatalogGame } from './steamCatalog';
import { sourceDisplayName } from './steamEnhancementLabels';
import { sanitizeFrontendError } from './core/frontendError';
import { tr } from './core/i18n';

type Handle = { remove: () => void };
const GD_TAB_PREFIX = 'gamedeck-native-';
function tabMasterPresent() {
  try {
    const ps = (window as any).DeckyPluginLoader?.plugins || (window as any).decky?.plugins || [];
    return Array.isArray(ps) && ps.some((p: any) => String(p?.name || '').toLowerCase().replace(/\s/g, '') === 'tabmaster');
  } catch { return false; }
}
function allSteamApps(): any[] {
  const cs = (window as any).collectionStore;
  try { return cs?.appTypeCollectionMap?.get?.('type-games')?.allApps || cs?.GetCollection?.('type-games')?.allApps || []; }
  catch { return []; }
}
function makeCollection(id: string, title: string, predicate: (g: CatalogGame) => boolean) {
  const apps = allSteamApps().filter((a: any) => { const g = catalogByAppId(Number(a?.appid || 0)); return !!g && predicate(g); });
  const map = new Map<number, any>(); for (const a of apps) map.set(Number(a.appid), a);
  return {
    id, displayName: title, allApps: apps, visibleApps: [...apps], apps: map,
    bAllowsDragAndDrop: false, bIsDeletable: false, bIsDynamic: false, bIsEditable: false,
    AsDeletableCollection: () => null, AsDragDropCollection: () => null, AsEditableCollection: () => null,
    GetAppCountWithToolsFilter: (f: any) => {
      if (typeof f?.Matches !== 'function') return apps.length;
      try { return apps.filter((a) => f.Matches(a)).length; } catch { return apps.length; }
    },
  };
}
function replaceCollection(node: any, collection: any): any {
  if (Array.isArray(node)) return node.map((x) => replaceCollection(x, collection));
  if (!isValidElement(node)) return node;
  const props: any = (node as any).props || {}; const next: any = {}; let changed = false;
  if (Object.prototype.hasOwnProperty.call(props, 'collection')) { next.collection = collection; changed = true; }
  if (Object.prototype.hasOwnProperty.call(props, 'children')) {
    const c = replaceCollection(props.children, collection);
    if (c !== props.children) { next.children = c; changed = true; }
  }
  return changed ? cloneElement(node as any, next) : node;
}
function tabSpecs() {
  const rows = getCatalogRows();
  const defs=new Map<string,{id:string,title:string,pred:(g:CatalogGame)=>boolean}>();
  for(const g of rows)for(const s of (g.sources||[])){
    const raw=String((s as any)?.provider||''); const title=sourceDisplayName(s);
    if(!raw||title==='GD'||defs.has(raw))continue;
    defs.set(raw,{id:'p-'+raw,title,pred:(x:CatalogGame)=>x.sources?.some((q:any)=>String(q.provider)===raw)});
    if(defs.size>=6)break;
  }
  return [
    { id: 'all', title: tr('Catalogue','Catalog'), pred: (_g: CatalogGame) => true },
    { id: 'installed', title: tr('Catalogue · installés','Catalog · installed'), pred: (g: CatalogGame) => !!g.installed },
    ...[...defs.values()],
  ];
}
function injectTabsDeep(root: any): boolean {
  const seen = new WeakSet<object>(); let injected = false;
  const walk = (x: any, depth = 0) => {
    if (injected || depth > 18 || !x || typeof x !== 'object' || seen.has(x)) return;
    seen.add(x);
    if (Array.isArray(x)) {
      const template = x.find((t: any) => t && typeof t === 'object' && t.id === 'AllGames' && t.content);
      if (template && !x.some((t: any) => String(t?.id || '').startsWith(GD_TAB_PREFIX))) {
        const custom = tabSpecs().map((sp) => {
          const col = makeCollection(GD_TAB_PREFIX + sp.id, sp.title, sp.pred);
          return { ...template, id: GD_TAB_PREFIX + sp.id, title: sp.title, content: replaceCollection(template.content, col), footer: { ...(template.footer || {}) },
            renderTabAddon: () => React.createElement('span', { className: (gamepadTabbedPageClasses as any)?.TabCount || '' }, col.visibleApps.length) };
        });
        x.unshift(...custom); injected = true; return;
      }
      for (const y of x) walk(y, depth + 1); return;
    }
    for (const k of Object.keys(x)) { if (k === '_owner' || k === 'return' || k === 'alternate') continue; try { walk(x[k], depth + 1); } catch {} }
  };
  walk(root); return injected;
}

/** Experimental clean-room tab injection. It never hides Steam's native tabs and fails closed.
 * TabMaster is looked for at each render of the library, not once when the plugin
 * starts — a TabMaster loaded after GameDeck no longer meets GameDeck's tabs, and one removed lets them come back. */
export function applyNativeCatalogTabs(): Handle {
  let alive = true;
  const marker = {active:true};
  let token: any;
  const renderPatches = new Set<any>();
  const patchedRenderFns = new Set<any>();
  const patch = (tree: any) => {
    if (!alive) return tree;
    const rp = findInReactTree(tree, (x: any) => typeof x?.renderFunc === 'function') as any;
    if (!rp || rp.renderFunc?.__gamedeckNativeTabs === true || rp.renderFunc?.__gamedeckNativeTabs?.active) return tree;
    const renderPatch = afterPatch(rp, 'renderFunc', (_a: any[], ret: any) => { if (!alive || tabMasterPresent()) return ret; try { injectTabsDeep(ret); } catch (e) { console.warn('[GameDeck] native tabs', sanitizeFrontendError(e)); } return ret; }) as any;
    if (renderPatch?.unpatch) renderPatches.add(renderPatch);
    (rp.renderFunc as any).__gamedeckNativeTabs = marker; patchedRenderFns.add(rp.renderFunc); return tree;
  };
  try { token = routerHook.addPatch('/library', patch as any); } catch (e) { console.warn('[GameDeck] native tabs unavailable', sanitizeFrontendError(e)); }
  return { remove: () => {
    alive = false; marker.active = false;
    try { if (token) routerHook.removePatch('/library', token); } catch {}
    for (const fn of patchedRenderFns) { try { delete fn.__gamedeckNativeTabs; } catch {} }
    for (const p of renderPatches) { try { p.unpatch?.(); } catch {} }
    patchedRenderFns.clear(); renderPatches.clear();
  } };
}
