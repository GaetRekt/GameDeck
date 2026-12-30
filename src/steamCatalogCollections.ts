import type { CatalogGame } from './steamCatalogState';
// Collections are opt-in because Steam synchronises user collections across devices. Their names, steamCatalogCollectionNames.
import { COLLECTION_NAMES, OWN_NAMES, PREFIX, collectionName, collectionSpecs, installedHere, keepCollectionIds, knownCollectionIds, ownCollection, type CollectionKey } from './steamCatalogCollectionNames';
export { COLLECTION_NAMES, collectionName, collectionSpecs, installedHere, knownCollectionIds, type CollectionKey };
export { hiddenInSteam, standaloneRows } from './steamCatalogCollectionNames';
type Collection = { displayName: string; allApps: any[]; Save: () => Promise<void>; Delete: () => Promise<void>;
  AsDragDropCollection: () => { AddApps: (a: any[]) => void; RemoveApps: (a: any[]) => void } };
/** A non-Steam shortcut's id is above 2^31: Steam hands it signed or unsigned depending on the store. */
const appKey = (app: any) => Number(app?.appid ?? 0) >>> 0;
/** A shelf named after a source (its provider, or a technical id such as « auto-muen93eb ») or an empty « [GameDeck] … »
 * shelf goes; a « [GameDeck] … » shelf with games made by hand stays. */
const TECHNICAL = /^(auto|manifest)-/i, STANDARD = new Set(Object.values(COLLECTION_NAMES).map((n) => n[2]));
const collectionId = (cs: any, c: any, name: string): string => String(c?.id || cs.GetCollectionIDByUserTag?.(name) || '');

export async function syncCollections(rows: CatalogGame[], standalone: readonly number[] = []) {
  const cs = (window as any).collectionStore,
    store = (window as any).appStore;
  if (!cs || !store) return { ok: false, error: 'Steam collectionStore indisponible' };
  const specs = collectionSpecs(rows, standalone);
  const marks = knownCollectionIds();
  let error = '';
  const providerIds = new Set(rows.flatMap((g) => g.sources?.map((s: any) => String(s.provider)) || []));
  let done = 0, failed = 0, changed = 0;
  const retired: Collection[] = [];
  for (const [key, games] of specs) {
    const name = collectionName(key);
    try {
      let c: Collection | undefined = await ownCollection(cs, key, marks, retired);
      // Nothing left to hold → emptied, then gone (an update set aside leaves « Catalogue · mises à jour » empty); never while
      // the catalogue reads empty. « À installer » is emptied and stays: TabMaster's tab of the playable games leaves out what it
      // holds, by its id, and says that it is broken once the collection is gone.
      if (!games.length) {
        const left = c?.allApps || [];
        if (c && (!left.length || rows.length)) {
          if (left.length) { c.AsDragDropCollection().RemoveApps([...left]); await c.Save(); }
          if (key === 'install') { marks[key] = collectionId(cs, c, name) || marks[key]; if (left.length) changed++; }
          else { await c.Delete(); delete marks[key]; changed++; }
        }
        done++; continue;
      }
      const ids = games.map((g) => Number(g.steam_appid || 0)).filter(Boolean);
      const ovs = ids.map((id) => store.GetAppOverviewByAppID?.(id) || store.m_mapApps?.get?.(id) || store.m_mapApps?.get?.(id | 0)).filter(Boolean);
      // Installed games with a Steam id and not one found in Steam is a failure, said — not an empty shelf.
      if (key === 'installed' && ids.length && !ovs.length) { failed++; error = `${name} : 0 jeu retrouvé dans Steam sur ${ids.length}`; continue; }
      if (!c && !ovs.length) { done++; continue; }  // no empty shelf is created
      if (!c) { c = cs.NewUnsavedCollection?.(name, undefined, []); if (c) await c.Save(); }
      if (!c) { failed++; continue; }
      const id = collectionId(cs, c, name); if (id) marks[key] = id;
      // Only what differs: emptying then refilling rewrote thousands of entries, and Steam sent every
      // collection to its cloud again, at each synchronisation even when nothing had changed.
      const current = c.allApps || [], wanted = new Set(ovs.map(appKey)), held = new Set(current.map(appKey));
      const gone = current.filter((app: any) => !wanted.has(appKey(app))), missing = ovs.filter((app: any) => !held.has(appKey(app)));
      if (gone.length) c.AsDragDropCollection().RemoveApps(gone);
      if (missing.length) c.AsDragDropCollection().AddApps(missing);
      if (gone.length || missing.length) { await c.Save(); changed++; }
      done++;
    } catch (e) {
      failed++; error = error || `${name} : ${String((e as any)?.message || e).slice(0, 160)}`;
      console.warn('[GameDeck] collection sync failed', name, e);
    }
  }
  keepCollectionIds(marks);
  if (!failed) for (const c of retired) { try { await c.Delete(); changed++; } catch (e) { console.warn('[GameDeck] old collection cleanup failed', e); } }
  try {
    for (const c of Array.from(cs.userCollections?.values?.() || []) as Collection[])
      if (c?.displayName?.startsWith(PREFIX) && !STANDARD.has(c.displayName.slice(PREFIX.length)) && (TECHNICAL.test(c.displayName.slice(PREFIX.length)) || providerIds.has(c.displayName.slice(PREFIX.length)) || !(c.allApps || []).length)) { await c.Delete(); changed++; }
  } catch (e) { console.warn('[GameDeck] technical collection cleanup failed', e); }
  return { ok: failed === 0, collections: done, failed, changed, ...(error ? { error } : {}) };
}
export async function removeGameDeckCollections() {
  const cs = (window as any).collectionStore;
  if (!cs?.userCollections) return { ok: false };
  const arr = Array.from(cs.userCollections.values()) as Collection[];
  const mine = new Set((Object.keys(COLLECTION_NAMES) as CollectionKey[]).flatMap(OWN_NAMES));
  const marked = new Set(Object.values(knownCollectionIds()).map(String));
  let n = 0;
  for (const c of arr) {
    if (c?.displayName?.startsWith(PREFIX) || mine.has(String(c?.displayName || '')) || marked.has(String((c as any)?.id || ''))) {
      await c.Delete();
      n++;
    }
  }
  keepCollectionIds({});
  return { ok: true, removed: n };
}
