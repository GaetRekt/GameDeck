/** Conception A: GameDeck in the console's merged store « Découvrir », through the contract between
 * plugins `nova.stores` (core/novaStores.ts, the same file as NovaHome's src/ui/novaStores.ts). GameDeck registers itself;
 * the reader (NovaHome) knows none of GameDeck's calls, and the order the plugins load in does not matter.
 *
 * - search → `search_catalog` (no console edition: those belong to ROMDeck), bounded by the reader (4 s); each game on its
 *   platform: a console game packed to run here (an emulator, a port) on its console, « Avec émulateur » / « Portage PC »;
 * - featured → GameSourceHub's « Découvrir » shelves when a source answers, else the first entries of the local catalogue;
 *   never during a game (asked only once no game runs);
 * - open → the game's sheet in the Catalogue (`openDiscoverySuggestion`); a game being installed: its job in Downloads;
 * - install (revision 4) → GameDeck's own install question opened at once for that game (the version advised, the storage), over a
 *   quiet page (InstallAsk), never over a second sheet of the game; B in it back to the merged store: the question stays
 *   GameDeck's, nothing is installed from the merged store;
 * - play (revision 4) → the installed game started as « Jouer » of its sheet does (storeSourceStart);
 * - details (revision 4) → the sheet's facts from the local index (storeSourceFacts), never the network;
 * - subscribe → `gamedeck-catalog-changed`.
 * Nothing kept beyond the call, nothing written to a log.
 * A row's console found later is told by the contract's own event (`nova-stores`, detail { id:
 * 'gamedeck' }: the one NovaHome's Découvrir listens to), and still by `gamedeck-catalog-changed` for GameDeck's own pages; an
 * add-on says so by its sources' data (« Contenu additionnel » / « Add-on », the reader's words); an edition named after its
 * soundtrack or its update gives its game's Steam number (`steam_game`, the backend's).
 * The backend answers a search at once (it waited up to 1.5 s for the consoles asked in the
 * background); while a row of the last answer waits for its console or its kind, GameDeck waits for the background pass
 * (`wait_identity_platforms`, the revision the rows carry) and tells the reader when something arrives — not on a clock.
 * A backend without that call: told again on that clock (ASK_AGAIN_MS). */
import { NOVA_STORES_EVENT, type Shelf, type StoreItem, type StoreSource } from './novaStores';
import { rpcWithTimeout } from './rpc';
import { gameRunning } from './gameActivity';
import { openDiscoverySuggestion } from './storeDiscoveryEntry';
import { discoveryShelves } from './discoveryResponse';
import { addOn, answeredEntry, askSteamLive, STEAM_LIVE_EVENT, editionBeyond, entryDetails, filesGone, gamePicture, gameTitle, igdbOf, oneRowPerGame, originYear, otherAppPicture, plainTitle, releasesArtwork, rowTitle, runningJobs, sureTitle, shownArtwork, steamNameOf, steamNumberOf, tileTitle, withSteamNumber, type Running } from './storeSourceFacts';


/** A game's title, never a release's (storeSourceFacts.gameTitle: the Catalogue's own tiles say it so too). */
export { gameTitle };
/** The answer to a game's id or to the key of a shelf's card (storeSourceFacts.answeredEntry: starting a game reads it too). */
export { answeredEntry };
/** Whether a row is an add-on (storeSourceFacts.addOn: the backend's word, or a card's own kind). */
export { addOn };

/** A catalogue row (search_catalog, a browse page, a GameSourceHub card) as the contract's item; null when it is not one.
 * Revision 4: its IGDB id and year (what makes one game of the same game in several places), `get: 'install'`, and
 * « installing » with its share while a job of the Catalogue runs for it (`running`, read once per answer). A row named with
 * an edition word its identity's name lacks gives none of that identity's keys, and its own title (storeSourceFacts). */
export function itemOf(x: any, lang: 'fr' | 'en', running?: Map<string, Running>, shortcut = false): StoreItem | null {
  // (a game not out yet its releases cannot be, « Fable » of 2027: the backend's title_year; nobody knows which game they are)
  if (!x || typeof x !== 'object' || x.other_game === true) return null;
  const id = typeof x.id === 'string' ? x.id : '';
  // Steam's name of the row's number (its store told it): the name every tile and sheet of the Catalogue shows
  const { own, beyond, steam: onSteam, title: ownTitle } = rowTitle(x);
  // closed and in the console's alphabet (« Антология GTA (Grand Theft Auto III, … » is no game of the merged store)
  // — unless Steam translated the word that makes the edition (« Grand Theft Auto V Version améliorée »): its own then, which
  // the other shops give too
  const title = ownTitle && onSteam && !beyond && !editionBeyond(ownTitle, onSteam) ? tileTitle(x, lang === 'fr') : ownTitle;
  if (!id || !title) return null;
  const job = running?.get(id);
  // A game the console has already, through a shortcut of Steam's library (installed by hand, another launcher): installed,
  // never « Installer avec le Catalogue » a second time (`shortcut`, found by the source at each answer)
  // (a job first: a game being updated is on its way, and says « Installé » beside while its copy still plays)
  const gone = filesGone(x), state = job ? 'installing' : x.update_available && !gone ? 'update' : x.installed && !gone ? 'installed' : shortcut ? 'installed' : 'available';
  // A console game packed to run here is on its console (the backend's origin_platform), said by what GameDeck gives
  const platform = typeof x.platform === 'string' && /^[a-z0-9_-]{1,32}$/.test(x.platform) ? x.platform : 'pc';
  const facts: string[] = [];
  if (platform !== 'pc' && x.platform_kind === 'emulator') facts.push(lang === 'fr' ? 'Avec émulateur' : 'With an emulator');
  if (platform !== 'pc' && x.platform_kind === 'port') facts.push(lang === 'fr' ? 'Portage PC' : 'PC port');
  // a game the console has through a shortcut of Steam's library is there, not the Catalogue's
  if (state === 'installed' || (job && x.installed && !gone)) facts.push(x.installed && !gone ? (lang === 'fr' ? 'Installé' : 'Installed') : lang === 'fr' ? 'Dans la bibliothèque' : 'In your library');
  if (state === 'update') facts.push(lang === 'fr' ? 'Mise à jour' : 'Update');
  // The number of versions is the sheet's, never a tile's fact
  if (addOn(x)) facts.unshift(lang === 'fr' ? 'Contenu additionnel' : 'Add-on');   // first: the reader keeps two facts
  // the game's own pictures only (IGDB, SteamGridDB, Steam: gamePicture) — never a download site's banner, which its host
  // refuses to other pages (a tile left as a text card: Black Ops 4's cover was steamrip.com's)
  const given = shownArtwork(x) || {};
  // « Inscryption Soundtrack Edition » is the game with its music — its game's number, not the soundtrack's (0: none)
  const borrowed = x.steam_game !== undefined && x.steam_game !== null;
  // THE Steam number of the row, decided once for every door (steamNumber.steamNumberOf: a package none, a soundtrack's
  // edition its game's, else Steam's live number once its store has told it), the same the Catalogue's sheet and tiles read
  const steam = steamNumberOf(x);
  // never the pictures of the number the row had before: its releases' instead
  const old = ['cover', 'header', 'hero'].some((kind) => otherAppPicture(given[kind], steam)) ? releasesArtwork(x) || {} : {};
  const drawn = (kind: string) => gamePicture(otherAppPicture(given[kind], steam) ? old[kind as 'cover'] : given[kind]);
  const art = { cover: drawn('cover'), header: drawn('header'), hero: drawn('hero') };
  const sure = !x.identity_unreliable && !beyond;
  // the identity of an edition named after its soundtrack or update is that edition's, not the game's: no IGDB id then
  // (nor for an edition Steam sells by itself, « Grand Theft Auto IV: The Complete Edition »: IGDB's number is the game's)
  const igdb = sure && !borrowed && !(typeof x.display_title === 'string' && editionBeyond(own, x.display_title)) ? igdbOf(x) : undefined;
  const keys = { ...(sure && steam > 0 && steam < 0x80000000 ? { steam } : {}), ...(igdb ? { igdb } : {}) };
  const year = originYear(x);
  return {
    source: 'gamedeck', id, title, platform, state,
    // contract revision 2 (NovaHome 0.31.0): a port or a game with its emulator is never the same tile as its console's ROM
    ...(platform !== 'pc' && (x.platform_kind === 'port' || x.platform_kind === 'emulator') ? { form: x.platform_kind } : {}),
    // contract revision 3 (NovaHome 0.32.0): adult content by the Catalogue's data (backend `adult`: IGDB's
    // « Erotic » theme, Steam's « Sexual Content » / « Nudity », a source's tag, an evident word of the title)
    ...(x.adult === true ? { adult: true as const } : {}),
    ...(Object.keys(keys).length ? { keys } : {}),
    ...(art.cover || art.header || art.hero ? { art: { ...(art.cover ? { portrait: art.cover } : {}), ...(art.header ? { landscape: art.header } : {}), ...(art.hero ? { hero: art.hero } : {}) } } : {}),
    ...(facts.length ? { facts: facts.slice(0, 2) } : {}),
    ...(Array.isArray(x.genres) ? { genres: x.genres.filter((g: unknown) => typeof g === 'string').slice(0, 4) } : {}),
    // contract revision 4: the Catalogue installs what it offers (its own question: version, storage, confirmation)
    ...(year ? { year } : {}), get: 'install' as const,
    ...(state === 'installing' && typeof job?.progress === 'number' ? { progress: job.progress } : {}),
  };
}

/** One tile per identity and platform — two catalogue rows of Bloodborne (LinuxRuleZ's and
 * another) were two tiles. The backend says each row's identity (IGDB's or Steam's number); a port stays apart. */
export function onePerIdentity(rows: any[]): any[] {
  const seen = new Set<string>();
  return (Array.isArray(rows) ? rows : []).filter((x) => {
    const id = x && typeof x.identity === 'string' ? x.identity : '';
    if (!id) return true;
    const key = `${id}|${x.platform || 'pc'}|${x.platform_kind || ''}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

type Call = (name: string, args: any[], ms: number) => Promise<any>;

/** A shortcut of Steam's library that is not Steam's game: its app id, its name, its program when Steam has said it. */
export type Shortcut = { appid: number; name: string; exe?: string };
/** A program that starts a console's game (an emulator, ROMDeck, an emulators' front-end), a client of GameDeck or one of
 *  GameDeck's own launchers (its game then says itself whether it is installed): never « this PC game is here ». */
const NOT_A_PC_GAME = /\/gamedeck\/launchers\/|\/romdeck\/|romdeck|\/Emulation\/|emudeck|retroarch|libretro|dolphin|duckstation|pcsx2|rpcs3|ppsspp|yuzu|ryujinx|suyu|citron|\bcemu\b|xemu|xenia|melonds|desmume|mgba|snes9x|bsnes|mupen|gopher64|\brmg\b|flycast|redream|azahar|lime3ds|citra|vita3k|shadps4|kyty|punes|mednafen|\bmame\b|\bares\b|simple64|nestopia|fceux|stella/i;
/** How long an answer waits for Steam to say the program of a shortcut named as one of its games (once per answer). */
export const SHORTCUT_EXE_MS = 800;
/** How long an answer waits for Steam's store to tell the rows' numbers today (steam_live_numbers; kept by the backend). */
export const LIVE_MS = 2500;
/** The rows of one answer whose words are waited for (the reader waits eight seconds for all of it). */
export const LIVE_ROWS = 48;
/** The Catalogue's games of an answer the console has already through a shortcut of Steam's library: a PC game, not installed
 *  by GameDeck nor being installed, and a shortcut of exactly its name (its edition words with it) whose program is a PC
 *  game's. A shortcut whose program Steam has not said yet is asked once, bounded; still unknown, the game is not claimed. */
export async function shortcutsHere(rows: any[], list: Shortcut[], exeOf?: (appid: number) => Promise<string>,
  running?: Map<string, Running>, ms = SHORTCUT_EXE_MS): Promise<Map<string, number>> {
  const out = new Map<string, number>();
  if (!Array.isArray(rows) || !Array.isArray(list) || !list.length) return out;
  const byName = new Map<string, Shortcut>();
  for (const s of list) {
    const k = s && Number.isInteger(s.appid) && s.appid >>> 0 >= 0x80000000 ? plainTitle(String(s.name || '')) : '';
    if (k && !byName.has(k)) byName.set(k, s);
  }
  const wanted: [string, Shortcut][] = [];
  for (const x of rows) {
    if (!x || typeof x.id !== 'string' || x.installed || x.update_available || running?.has(x.id)) continue;
    if ((typeof x.platform === 'string' && x.platform !== 'pc') || x.platform_kind) continue;
    const named = typeof x.display_title === 'string' && x.display_title.trim() ? x.display_title : x.title;
    // Steam's name too, once it told it (« HITMAN World of Assassination » is « HITMAN 3: The Disruptor Pack / … » here)
    const steam = steamNameOf(x), names = [named, x.title, steam && !editionBeyond(String(x.title || ''), steam) ? steam : ''];
    const hit = names.map((t) => (t ? byName.get(plainTitle(gameTitle(sureTitle(x, t)))) : undefined)).find(Boolean);
    if (hit) wanted.push([x.id, hit]);
  }
  if (!wanted.length) return out;
  const exes = new Map<number, string>();
  const unknown = [...new Set(wanted.filter(([, s]) => !s.exe).map(([, s]) => s.appid))];
  if (unknown.length && typeof exeOf === 'function') {
    let bound: ReturnType<typeof setTimeout> | undefined;
    await Promise.race([
      Promise.all(unknown.map(async (id) => { try { const e = await exeOf(id); if (typeof e === 'string' && e) exes.set(id, e); } catch { /* not said */ } })),
      new Promise<void>((done) => { bound = setTimeout(done, ms); }),
    ]);
    if (bound) clearTimeout(bound);
  }
  for (const [id, s] of wanted) {
    const exe = s.exe || exes.get(s.appid) || '';
    if (exe && !NOT_A_PC_GAME.test(exe)) out.set(id, s.appid >>> 0);
  }
  return out;
}

/** The first search after a start gave Galaxy, Breath of the Wild, Odyssey or GT3 in « pc » — their
 * identity's consoles are asked in the background (identity_platforms), never during the call. A row that says so
 * (`platform_pending`) makes GameDeck tell the reader, a little later, that its answer changed.
 * Told twice only (9 and 25 s), while a cold console took 55 to 60 s: now told again and again,
 * further and further apart, as long as the last answer still has a row waiting for its console — 90 s at most. */
export const ASK_AGAIN_MS = [3000, 6000, 10000, 15000, 25000, 40000, 60000, 90000] as const;
/** One wait for the background pass lasts at most WAIT_S seconds; WAIT_ROUNDS of them at most per answer. */
export const WAIT_S = 20;
export const WAIT_ROUNDS = 8;
/** How long the online catalogue is awaited alone before the local list is prepared beside it. */
const LOCAL_AFTER_MS = 1200;

/** How the source opens a game of the Catalogue: its sheet, or (revision 4) its own install question at once, without a sheet
 *  (`intent: 'install'`), B in that question going back where the player came from (`returnTo: 'nova'`). */
export type Opening = { intent?: 'install'; returnTo?: 'nova' };
/** Revision 4, what the plugin hands in (storeSourceStart): its own launch of an installed game, the Downloads page on a job. */
export type Extra = { play?: (row: any) => boolean | Promise<boolean>; progress?: (job: string) => boolean;
  /** Steam's library shortcuts (read at each answer), the program of one when Steam has not said it yet, and starting one. */
  shortcuts?: () => Shortcut[]; exeOf?: (appid: number) => Promise<string>; run?: (appid: number) => boolean };
/** A job's state is read with the answer it goes with, bounded: a backend late or without it only leaves « installing » out. */
export const JOBS_MS = 1500;
/** At most this many catalogue entries read at once for `details`, each bounded (the reader bounds the whole call to 4 s). */
export const DETAILS_AT_ONCE = 4, ENTRY_MS = 3500;

export function gameDeckStore(call: Call = rpcWithTimeout, open: (card: unknown, o?: Opening) => boolean = openDiscoverySuggestion,
  playing: () => boolean = gameRunning, win: any = (globalThis as any).window || globalThis, extra: Extra = {}): StoreSource {
  const rows = new Map<string, any>();   // the rows of the last answer, to open a game with what the Catalogue knows of it
  let running = new Map<string, Running>();   // the Catalogue's jobs at the last answer, by catalogue id
  const here = new Map<string, number>();   // the games of the answers the console has through a library shortcut
  // each answer says again what it found (a game of the shelves stays playable after a search); never more than 400 kept
  const look = async (list: any[], lang: 'fr' | 'en' = 'fr') => {
    // Steam's store asked for the rows' numbers as it tells them today (steamNumber.askSteamLive), beside the shortcuts
    // within LIVE_MS; out of time, asked again in the background (the backend keeps what it read): the merged store is told
    // then (subscribe) and asks again
    // (a long answer, every collection of the online catalogue: its first rows are waited for, the others are told after)
    const words = lang === 'en' ? 'english' : 'french', live = askSteamLive(call, list.slice(0, LIVE_ROWS), words, '', LIVE_MS, 240, 20000);
    if (list.length > LIVE_ROWS) void live.then(() => askSteamLive(call, list.slice(LIVE_ROWS), words, '', LIVE_MS, 240, 20000)).catch(() => undefined);
    let all: Shortcut[] = [];
    try { all = typeof extra.shortcuts === 'function' ? extra.shortcuts() : []; } catch { all = []; }
    let found = new Map<string, number>();
    const names = () => list.map((x) => steamNameOf(x)).join('\n'), before = names();
    const match = async () => { try { found = await shortcutsHere(list, all, extra.exeOf, running); } catch { /* nothing found */ } };
    await match();
    await live;
    if (names() !== before) await match();   // Steam has just named them: a shortcut may bear that name
    for (const x of list) if (x && typeof x.id === 'string' && !found.has(x.id)) here.delete(x.id);
    for (const [id, app] of found) { if (here.size >= 400) here.clear(); here.set(id, app); }
  };
  const itemsOf = (list: any[], lang: 'fr' | 'en') => oneRowPerGame(list).map((x) => itemOf(x, lang, running, here.has(x?.id))).filter((x): x is StoreItem => !!x);
  const jobs = async () => { try { return runningJobs(await call('get_torrent_jobs', [], JOBS_MS)); } catch { return new Map<string, Running>(); } };
  const keep = (list: any[]) => { rows.clear(); for (const x of list) if (x && typeof x.id === 'string') rows.set(x.id, x); };
  let again: ReturnType<typeof setTimeout> | null = null, step = 0, asked = '';
  const restart = (what: string) => { if (what !== asked) { asked = what; step = 0; } };   // another search: told again from the start
  const waiting = () => Array.from(rows.values()).some((x) => x && x.platform_pending === true);
  const announce = () => {
    const Ev = win.CustomEvent || CustomEvent;
    // The contract's event first — NovaHome's Découvrir listens to `nova-stores`, not to GameDeck's own
    try { win.dispatchEvent?.(new Ev(NOVA_STORES_EVENT, { detail: { id: 'gamedeck' } })); } catch { /* nobody listens */ }
    try { win.dispatchEvent?.(new Ev('gamedeck-catalog-changed', { detail: { reason: 'platforms' } })); } catch { /* nobody listens */ }
  };
  const tell = () => {
    again = null;
    step += 1;
    announce();
    if (step < ASK_AGAIN_MS.length && waiting()) again = setTimeout(tell, ASK_AGAIN_MS[step] - ASK_AGAIN_MS[step - 1]);
  };
  const later = (list: any[]) => {
    if (!list.some((x) => x && x.platform_pending === true)) { if (again) clearTimeout(again); again = null; step = 0; return; }
    if (again || step >= ASK_AGAIN_MS.length) return;
    again = setTimeout(tell, step ? ASK_AGAIN_MS[step] - ASK_AGAIN_MS[step - 1] : ASK_AGAIN_MS[0]);
  };
  // Told when the background pass learns something. Each answer starts its own watch (the last one wins).
  let watching = 0;
  const watch = async (list: any[]) => {
    const token = ++watching;
    later(list);   // that clock until the backend shows it can say when something arrives
    if (!list.some((x) => x && x.platform_pending === true)) return;
    // the revision the answer was made at: what arrived since is told at once
    let since = list.reduce((m, x) => (x && Number.isInteger(x.platform_revision) ? Math.max(m, x.platform_revision) : m), -1);
    for (let round = 0; round <= WAIT_ROUNDS && token === watching && waiting(); round++) {
      let got: any = null;
      const wait = round ? WAIT_S : 0;
      try { got = await call('wait_identity_platforms', [since, wait], (wait + 5) * 1000); } catch { got = null; }
      if (token !== watching) return;
      const rev = got && typeof got === 'object' && !Array.isArray(got) ? Number(got.revision) : NaN;
      if (!Number.isInteger(rev) || rev < 0) return;   // a backend without the call: told on the clock
      if (!round && again) { clearTimeout(again); again = null; }
      if (since >= 0 && rev !== since) announce();
      since = rev;
      if (!got.busy) return;   // nothing is asked in the background any more: nothing more will arrive
    }
  };
  const rowOf = (item: StoreItem) => rows.get(item.id) || { id: item.id, title: item.title, store_appid: item.keys?.steam || 0 };
  const mine = (item: StoreItem) => !!item && item.source === 'gamedeck' && typeof item.id === 'string';
  // a game being installed: its job in the Downloads page, focus on it (« Voir le téléchargement »)
  const follow = (item: StoreItem) => { const job = running.get(item.id)?.job; return !!job && typeof extra.progress === 'function' && extra.progress(job); };
  const go = (item: StoreItem, o?: Opening) => mine(item) && (follow(item) || (o ? open(rowOf(item), o) : open(rowOf(item))));
  return {
    // A place on screen, never the plugin's name — no `product`
    version: 1, id: 'gamedeck', plugin: 'GameDeck', kinds: ['pc'],
    place: { fr: 'Catalogue', en: 'Catalog' },
    async search(q, o) {
      const text = String(q || '').trim();
      if (text.length < 2) return [];
      const [got, now] = await Promise.all([call('search_catalog', [text.slice(0, 120), Math.max(1, Math.min(30, o?.limit || 12))], 4000), jobs()]);
      running = now;
      const all = onePerIdentity(Array.isArray(got) ? got : []);
      await look(all, o?.lang === 'en' ? 'en' : 'fr');
      const list = oneRowPerGame(all);   // once Steam told the numbers: two rows of one game give one tile
      restart(`search:${text.toLowerCase()}`); keep(list); void watch(list);
      return itemsOf(list, o?.lang === 'en' ? 'en' : 'fr');
    },
    async featured(o) {
      if (playing()) return [];   // nothing during a game
      const lang = o?.lang === 'en' ? 'en' : 'fr', limit = Math.max(1, Math.min(24, o?.limit || 12));
      const shelves: Shelf[] = [];
      const seen: any[] = [];
      const once = new Set<string>();   // One tile per identity across the shelves too
      const fresh = (items: any[], met = once) => (Array.isArray(items) ? items : []).filter((x: any) => {
        const id = x && typeof x.identity === 'string' && x.identity ? `${x.identity}|${x.platform || 'pc'}|${x.platform_kind || ''}` : '';
        if (!id) return true;
        if (met.has(id)) return false;
        met.add(id);
        return true;
      });
      const asked = jobs();
      // The local list, its Steam numbers read, is prepared while the online catalogue is still awaited: begun after it, it came past the
      // eight seconds the merged store leaves a source
      let spare: Promise<{ items: any[]; shelf: Shelf | null }> | null = null;
      const local = () => spare ||= (async () => {
        const page = await call('get_catalog_browse_page', ['', 0, limit, 'all', false, 'all', 'all'], 6000);
        running = await asked;
        const items = page?.ok ? fresh(page.items, new Set()) : [];
        await look(items, lang);
        const list = itemsOf(items, lang);
        return { items, shelf: list.length ? { id: 'gamedeck-catalogue', title: { fr: 'Dans le Catalogue', en: 'In the Catalog' }, items: list } : null };
      })();
      const early = setTimeout(() => { void local().catch(() => undefined); }, LOCAL_AFTER_MS);
      try {
        const d = await call('get_gsh_discovery', ['home', {}], 6000);
        if (d?.ok) clearTimeout(early);
        running = await asked;
        // every collection of GameSourceHub, in its order, their titles already in Steam's language (discoveryShelves); a game no
        // source has is not the Catalogue's to install
        const shelvesOf = (d?.ok ? discoveryShelves(d.sections, true) : []).map((sh) => ({ sh, items: fresh(sh.items).slice(0, limit) }));
        await look(shelvesOf.flatMap((s) => s.items), lang);
        for (const { sh, items } of shelvesOf) {
          seen.push(...items);
          const list = itemsOf(items, lang);
          const title = sh.title.trim().slice(0, 60);
          if (list.length && title) shelves.push({ id: `gamedeck-${shelves.length}`, title: { fr: title, en: title }, items: list });
        }
      } catch { /* no GameSourceHub: the local catalogue below */ }
      clearTimeout(early);
      if (!shelves.length) {
        const { items, shelf } = await local();
        if (!items.length) return [];
        seen.push(...items);
        if (shelf) shelves.push(shelf);
      }
      restart('featured'); keep(seen); void watch(seen);
      return shelves;
    },
    open: (item) => go(item),
    // Revision 4: the sheet opens with GameDeck's own install question for this game (version, storage, confirmation), focus
    // in it; B there goes back to the merged store. Nothing is ever installed without that question.
    install: (item) => go(item, { intent: 'install', returnTo: 'nova' }),
    // Revision 4: an installed game started by GameDeck (its Steam shortcut, else its own launch); false when it cannot
    async play(item) {
      if (!mine(item)) return false;
      // a game the console has through a library shortcut: that shortcut, as Steam's own « Jouer » would
      const app = here.get(item.id);
      if (app && typeof extra.run === 'function') { try { return extra.run(app) === true; } catch { return false; } }
      if (typeof extra.play !== 'function') return false;
      try { return (await extra.play(rowOf(item))) === true; } catch { return false; }
    },
    // Revision 4: the facts of the Catalogue's games, read in its local index (get_catalog_entry), never on the network,
    // never during a game; a game the index does not know is told by the row of the last answer
    async details(items, o) {
      if (playing() || !Array.isArray(items)) return [];
      const lang = o?.lang === 'en' ? 'en' : 'fr';
      const asked = items.filter(mine).slice(0, 24), out: unknown[] = [];
      for (let at = 0; at < asked.length; at += DETAILS_AT_ONCE) {
        await Promise.all(asked.slice(at, at + DETAILS_AT_ONCE).map(async (item) => {
          let entry: any = null;
          try { entry = await call('get_catalog_entry', [item.id], ENTRY_MS); } catch { entry = null; }
          const row = rows.get(item.id), known = answeredEntry(item.id, entry), x = known && row?.platform ? { platform: row.platform, ...known } : known || row;   // its console: the row says it
          // THE Steam number of the row (its logo, its press): the sheet's, never a package's borrowed one
          const game = row?.steam_game;   // the entry does not say it: the row of the answer does
          if (x) out.push(entryDetails(item.id, withSteamNumber(game !== undefined && game !== null ? { ...x, steam_game: game } : x), lang));
        }));
      }
      return out;
    },
    subscribe(cb) {
      const on = () => { try { cb(); } catch { /* the reader goes on */ } };
      // the Catalogue changed, or Steam's store told the rows' numbers today (a number may have changed: Black Ops 6)
      try { win.addEventListener?.('gamedeck-catalog-changed', on); win.addEventListener?.(STEAM_LIVE_EVENT, on); } catch { return () => undefined; }
      return () => { try { win.removeEventListener?.('gamedeck-catalog-changed', on); win.removeEventListener?.(STEAM_LIVE_EVENT, on); } catch { /* gone */ } };
    },
  };
}
