/** The installation of a client that brings its game, followed to its end wherever the player is: it may take several
 * minutes (3 GB), and the page that started it is left long before. Its Steam shortcut is made once the client is placed —
 * by whoever follows, never by the page alone — and, when no page shows it any more, its end is said by a notification.
 * One follower per client; a page opened again takes the running one up. */
import { gameOver, gameRunning } from './gameActivity';
import { onModuleReset } from './moduleReset';

export type Followed = { pair: string; gameId: string; end: Promise<string> };
type Watch = (text: string) => void;
type Running = Followed & { said: string; watchers: Set<Watch> };
const running = new Map<string, Running>();
let life = 1;
onModuleReset(() => { life++; running.clear(); });

export type FollowWork = {
  /** Waits for the client to be placed (throws what went wrong); `alive` is false once the plugin is gone. */
  place: (alive: () => boolean, say: Watch) => Promise<void>;
  /** Makes the Steam shortcut and gives the words of the end. */
  shortcut: (alive: () => boolean) => Promise<string>;
  /** Said when no page watches: the words, and whether it failed. */
  tell: (text: string, failed: boolean) => void;
  words: (error: unknown) => string;
};

export function followStandalone(pair: string, gameId: string, work: FollowWork): Followed {
  const known = running.get(pair);
  if (known) return known;
  const born = life, alive = () => born === life;
  const row: Running = { pair, gameId, said: '', watchers: new Set(), end: Promise.resolve('') };
  const say: Watch = (text) => { row.said = text; for (const w of [...row.watchers]) { try { w(text); } catch { /* a page going away */ } } };
  row.end = (async () => {
    try {
      await work.place(alive, say);
      // Nobody on the page: Steam's library is not touched under a game, as for every other background entry
      if (!row.watchers.size && gameRunning()) await gameOver('standalone:' + pair, 0);
      const text = await work.shortcut(alive);
      if (alive() && !row.watchers.size) work.tell(text, false);
      return text;
    } catch (error) {
      if (alive() && !row.watchers.size && !(error as any)?.cancelled) work.tell(work.words(error), true);
      throw error;
    } finally { if (running.get(pair) === row) running.delete(pair); }
  })();
  row.end.catch(() => undefined);   // said above when no page waits for it
  running.set(pair, row);
  return row;
}
/** The running installation of one of these games, if any. */
export function followedAmong(gameIds: readonly string[]): Followed | undefined {
  return [...running.values()].find((x) => gameIds.includes(x.gameId));
}
/** A page shows the progress until it calls the returned stop; what was said last is said at once. */
export function watchStandalone(pair: string, watch: Watch): () => void {
  const row = running.get(pair);
  if (!row) return () => undefined;
  row.watchers.add(watch);
  if (row.said) watch(row.said);
  return () => { row.watchers.delete(watch); };
}

/** Reads that fail now and then (a console asleep, the backend restarting) do not end the following: twelve in a row do. */
export function patientRead<A extends any[]>(read: (...args: A) => Promise<any>, tries = 12, wait = (ms: number) => new Promise((r) => setTimeout(r, ms))): (...args: A) => Promise<any> {
  return async (...args) => {
    for (let left = tries - 1; ; left--) {
      try { return await read(...args); } catch (error) { if (left <= 0) throw error; await wait(5000); }
    }
  };
}
