export type GameUpdateRow = {
  catalog_id: string;
  title?: string;
  installed_version?: string;
  version?: string;
  provider?: string;
  source_id?: string;
};

const KEY = 'gamedeck-game-updates-v2';
const MAX_AGE = 6 * 60 * 60 * 1000;
let rows = new Map<string, GameUpdateRow>();
let hydrated = false;
let version = 0;
const listeners = new Set<() => void>();

function hydrate() {
  if (hydrated) return;
  hydrated = true;
  try {
    const raw = sessionStorage.getItem(KEY);
    const doc = raw ? JSON.parse(raw) : null;
    if (!doc || Date.now() - Number(doc.savedAt || 0) > MAX_AGE || !Array.isArray(doc.items)) return;
    rows = new Map(doc.items.filter((x:any)=>x?.catalog_id).map((x:any)=>[String(x.catalog_id), x]));
  } catch {}
}

export function replaceGameUpdates(items: any[]) {
  hydrate();
  const next = new Map<string, GameUpdateRow>();
  for (const raw of items || []) {
    const id = String(raw?.catalog_id || '');
    if (!id) continue;
    next.set(id, {
      catalog_id:id, title:String(raw?.title || ''), installed_version:String(raw?.installed_version || ''),
      version:String(raw?.version || ''), provider:String(raw?.provider || ''), source_id:String(raw?.source_id || ''),
    });
  }
  rows = next; version++;
  try { sessionStorage.setItem(KEY, JSON.stringify({savedAt:Date.now(),items:Array.from(rows.values()).slice(0,2000)})); } catch {}
  for (const fn of listeners) { try { fn(); } catch {} }
  return getGameUpdateSnapshot();
}

export function getGameUpdate(catalogId: unknown) {
  hydrate();
  return rows.get(String(catalogId || '')) || null;
}

export function projectGameUpdateState<T extends Record<string, any>>(game: T): T {
  hydrate();
  if (!game || !game.id || !String(game.installed_version || '').trim()) return game;
  const hit = rows.get(String(game.id));
  if (!hit) {
    if (!game.update_available && !game.update_version && !game.update_provider && !game.update_source_id) return game;
    return {...game, update_available:false, update_version:null, update_provider:null, update_source_id:null};
  }
  if (game.update_available && String(game.update_version||'')===String(hit.version||'') && String(game.update_source_id||'')===String(hit.source_id||'')) return game;
  return {...game, update_available:true, update_version:hit.version || null, update_provider:hit.provider || null, update_source_id:hit.source_id || null};
}

export function projectCatalogUpdates<T extends Record<string, any>>(games: T[]): T[] {
  return (games || []).map(projectGameUpdateState);
}

export function getGameUpdateSnapshot() {
  hydrate();
  return {version, items:Array.from(rows.values())};
}

export function subscribeGameUpdates(fn: () => void) {
  listeners.add(fn); return () => listeners.delete(fn);
}
