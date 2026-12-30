import { searchArtworkCandidates } from './searchArtwork';
export type SearchArtworkTarget = { image: HTMLImageElement; container: HTMLElement; game: any; key: string };
const owned = '[data-gd-search-artwork]';

/** Read the exact app identity seen on a console; fail closed when Steam changes shape. */
export function nativeSearchAppId(image: HTMLImageElement): number {
  try {
    const tagged = image.closest('[data-appid],[data-app-id]');
    const value = Number(tagged?.getAttribute('data-appid') || tagged?.getAttribute('data-app-id') || 0);
    if (Number.isInteger(value) && value && value >= -0x80000000 && value <= 0xffffffff) return value >>> 0;
    let fiber = (image as any)[Object.keys(image).find(key => key.startsWith('__reactFiber')) || ''];
    for (let depth = 0; fiber && depth < 12; depth++, fiber = fiber.return) {
      const props = fiber.memoizedProps || {}, app = props.app || props.overview || props.appOverview;
      const raw = props.appid ?? props.appId ?? app?.appid;
      if (raw == null) continue;
      const value = Number(raw);
      if (Number.isInteger(value) && value && value >= -0x80000000 && value <= 0xffffffff) return value >>> 0;
    }
  } catch { /* No identity is safer than filling a different game's tile. */ }
  return 0;
}

export function nativeSearchArtworkTargets(doc: Document, lookup: (id: number) => any): SearchArtworkTarget[] {
  const win = doc.defaultView, result: SearchArtworkTarget[] = [];
  if (!win) return result;
  for (const image of Array.from(doc.querySelectorAll<HTMLImageElement>('img')).slice(0, 512)) {
    if (result.length >= 32) break;
    if (image.closest(owned) || !image.complete || !image.naturalWidth || !/^data:image\/svg\+xml[;,]/i.test(image.currentSrc || image.src)) continue;
    const rect = image.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0 || rect.bottom <= 0 || rect.right <= 0 || rect.top >= win.innerHeight || rect.left >= win.innerWidth) continue;
    const appid = nativeSearchAppId(image), game = appid >= 0x80000000 ? lookup(appid) : null;
    if (!game || (Number(game.steam_appid) >>> 0) !== appid || !searchArtworkCandidates(game).length) continue;
    const container = image.parentElement?.parentElement;
    if (!container || win.getComputedStyle(container).position !== 'relative') continue;
    if ([image, image.parentElement!, container].some(node => win.getComputedStyle(node).backgroundImage.includes('url('))) continue;
    if (Array.from(container.querySelectorAll('img')).some(other => other !== image && !other.closest(owned) && other.complete && other.naturalWidth && !/^data:image\/svg\+xml[;,]/i.test(other.currentSrc || other.src))) continue;
    const box = container.getBoundingClientRect();
    if (Math.abs(box.width - rect.width) > 2 || Math.abs(box.height - rect.height) > 2) continue;
    result.push({ image, container, game, key: `${appid}:${image.id || result.length}` });
  }
  return result;
}

/** Ignore our own images and unrelated Steam animations to avoid observer loops. */
export function searchArtworkMutationRelevant(records: MutationRecord[]): boolean {
  const relevant = (node: Node) => node.nodeType === 1 && !(node as Element).closest?.(owned)
    && ((node as Element).matches?.('img') || !!(node as Element).querySelector?.('img:not([data-gd-search-artwork] img)'));
  return records.some(record => record.type === 'attributes' ? relevant(record.target)
    : [...Array.from(record.addedNodes), ...Array.from(record.removedNodes)].some(relevant));
}
