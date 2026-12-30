import { rpcWithTimeout } from './rpc';

/** Portrait capsules of recent Steam apps, named by the store API under hashed paths (many
 * store tiles showed a banner because `steam/apps/<id>/library_600x900_2x.jpg` no longer exists for them).
 * Tiles ask for one when their picture fails or turns out horizontal; the requests of one screen go in one call. For Steam's
 * stand-in made of a banner (FINAL FANTASY XIII-2), the backend gives the game's IGDB cover instead (core/steam_made_covers.py). */
/** Steam's store or IGDB only: the backend checked the address's whole shape (steam_store_capsules.SAFE_FILE, steam_made_covers.IGDB). */
const ALLOWED = /^https:\/\/(shared\.akamai\.steamstatic|images\.igdb)\.com\//;
const resolved = new Map<number, string>();
const waiting = new Map<number, Array<() => void>>();
/** Asked again after a call that failed, 15 s, one minute then five later. */
const RETRY_MS = [15000, 60000, 300000];
const failures = new Map<number, number>();
let timer: ReturnType<typeof setTimeout> | null = null;

export function steamCapsule(appid: number): string | undefined { return resolved.get(appid); }

export function requestSteamCapsule(appid: number, done: () => void): void {
  if (!Number.isSafeInteger(appid) || appid <= 0 || appid >= 0x80000000) return;
  if (resolved.has(appid)) { done(); return; }
  const list = waiting.get(appid);
  if (list) { list.push(done); return; }
  waiting.set(appid, [done]);
  if (!timer) timer = setTimeout(() => void flush(), 120);
}

async function flush(): Promise<void> {
  timer = null;
  const batch = [...waiting.entries()].slice(0, 100);
  for (const [id] of batch) waiting.delete(id);
  let reply: Record<string, unknown> = {};
  try { reply = (await rpcWithTimeout('steam_store_covers', [batch.map(([id]) => id)], 20000)) || {}; } catch { reply = {}; }
  const unanswered: typeof batch = [];
  for (const row of batch) {
    const [id, callbacks] = row;
    // An app the answer does not name was not looked up (the call failed, the network is not back yet): that is not
    // « no capsule », nothing is kept
    if (!Object.prototype.hasOwnProperty.call(reply, String(id))) { unanswered.push(row); continue; }
    failures.delete(id);
    const url = reply[String(id)];
    resolved.set(id, typeof url === 'string' && ALLOWED.test(url) ? url : '');
    if (resolved.size > 2000) resolved.delete(resolved.keys().next().value!);
    for (const callback of callbacks) { try { callback(); } catch { /* a closed tile */ } }
  }
  askAgain(unanswered);
  if (waiting.size && !timer) timer = setTimeout(() => void flush(), 120);
}


/** Asked again for the tiles that wait, further and further apart, then left until a tile asks by itself. */
function askAgain(rows: [number, Array<() => void>][]): void {
  const later = new Map<number, typeof rows>();
  for (const row of rows) {
    const failed = failures.get(row[0]) || 0;
    if (failures.size > 2000) failures.clear();
    failures.set(row[0], failed + 1);
    const wait = RETRY_MS[failed];
    if (wait) later.set(wait, [...(later.get(wait) || []), row]); else failures.delete(row[0]);
  }
  for (const [wait, list] of later) setTimeout(() => { for (const [id, callbacks] of list) for (const done of callbacks) requestSteamCapsule(id, done); }, wait);
}
