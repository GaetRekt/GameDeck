/** The settings, once the backend really gives them.
 *
 * While it starts it refuses the question, and an empty answer is not « nothing was changed »: taken for settings, it
 * put everything that is on by default on Steam's pages, even for a player who had turned it off. null: not known after
 * `tries` questions, or nobody waits for them any more. `tell` hears one failure, the seventh. */
export async function settingsWhenReady(ask: () => Promise<any>, opts: {
  alive: () => boolean; tries: number; wait?: (ms: number) => Promise<void>; tell?: (error: unknown) => void;
}): Promise<any | null> {
  const wait = opts.wait || ((ms: number) => new Promise<void>((r) => setTimeout(r, ms)));
  for (let i = 0; i < opts.tries && opts.alive(); i++) {
    try {
      const st = await ask();
      if (st && typeof st === 'object' && Object.keys(st).length) return st;
    } catch (e) { if (i === 6) opts.tell?.(e); }
    if (i + 1 < opts.tries && opts.alive()) await wait(i < 6 ? Math.min(8000, 500 * 2 ** i) : 30000);
  }
  return null;
}
