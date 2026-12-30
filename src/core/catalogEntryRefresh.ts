/** Entry-only invalidation: acknowledge the revision read before the async RPC. */
export function watchCatalogEntry(id: string, appId: number, wake: () => void) {
  let revision = 0, read = -1;
  const changed = (event: Event) => {
    const detail = (event as CustomEvent).detail || {};
    const targetId = String(detail.id || detail.catalog_id || '');
    if (targetId && targetId !== id) return;
    const targetApp = Number(detail.appId || 0);
    if (event.type === 'gamedeck-session-ended' && (!appId || targetApp !== appId)) return;
    if (targetApp && appId && targetApp !== appId) return;
    ++revision; wake();
  };
  const events = ['gamedeck-catalog-changed', 'gamedeck-session-ended'];
  for (const type of events) window.addEventListener(type, changed);
  return {
    pending: () => revision !== read,
    revision: () => revision,
    didRead: (captured: number) => { read = captured; },
    remove: () => { for (const type of events) window.removeEventListener(type, changed); },
  };
}
