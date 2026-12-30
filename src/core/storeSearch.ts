/** Explicit search transaction shared by the header and local catalogue screen. */
let pending: string | null = null;
let displayed = '';
export function resetStoreSearch() {displayed = '';pending = '';}
export function requestStoreSearch(value: string, discovery = false) {
  displayed = String(value || '').trim().slice(0, 180); pending = displayed;
  if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent(discovery ? 'gamedeck-discovery-search' : 'gamedeck-store-search',{detail:{query:displayed}}));
}
export function peekStoreSearch() { return pending; }
export function currentStoreSearch() { return displayed; }
export function consumeStoreSearch() { const query = pending; pending = null; return query; }
