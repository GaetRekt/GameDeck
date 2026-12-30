import {providerLabel} from '../core/sourceLabel';
import { focusTransferRow } from '../core/storeEntryFocus';
import type { ScreenCtx } from '../app';
import {StoreFilterControl,StoreFilterStyles} from '../core/storeFilterControl';
import { listSaid, StoreEmpty, StoreListBar, StoreListGrid, StoreListPage, type StoreFilter, type StoreListTools } from '../core/storeList';
import { letterAt, openLetters, type Letters } from '../core/storeLetters';
import { useStorePages } from '../core/storePage';
import { tileTransfers } from '../core/tileTransfers';
import { filesGone } from '../core/filesGone'; import { clearGone } from '../core/forgetGone'; import { catalogSheetActs, playThere, playTile, refreshFacts } from '../core/catalogSheetActs'; import { picture, Tile, tileVerb, type Card } from '../core/storeTile';
import { resolveInstalledStoreRoute } from '../core/installedStoreRoute';
import { gameTaxonomyLabels } from '../core/gameTaxonomyLabels';
import { useSteamLocale } from '../core/useSteamLocale';
import {withReleaseContext,plainProblem,releaseListError,emptyReleaseList,NOT_OFFERED,notOfferedText} from '../core/releaseListContext';
import { useStoreGridResume } from '../core/storeGridResume';
import { scheduleTileReturn, tileToReturnTo } from '../core/storeTileReturn';
import { openFullscreenStore } from '../core/storeNavigation';
import { StoreAction } from '../core/storeAction';
import { consumeStoreSearch, peekStoreSearch } from '../core/storeSearch';
import { emptyLocalResult } from '../core/storeStandalone';
import { storeGameActivity } from '../core/storeGameActivity';
/** The alternative GameDeck catalogue: local SQLite pages + lazy CDN artwork.
 * No background metadata API fetch, no Steam-shortcut creation, no hidden preloading.
 *
 * Tiles are keyed by grid slot, so turning a page (LT / RT, ▼ from the last row)
 * keeps the controller on the same slot instead of dropping the focus of a tile that
 * no longer exists; returning from a game puts the focus back on that game; a late
 * answer for a previously opened game can never replace the selected one (the install
 * used to target whatever answered last); « Source » lists the real providers; an index
 * being rebuilt is retried automatically.
 *
 * The grid is made of explicit rows (ControllerGrid): Steam's D-pad moves ←/→
 * inside a row and keeps the column between rows on real hardware.
 */
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { useInstallPhase } from '../core/installBusyLabel';
import { filtersSummary, patchInstalled, removalReason, showsAdult, withoutAdult } from '../core/storeGridInstallState';
import { ButtonItem, Focusable, PanelSection, PanelSectionRow, TextField } from '@decky/ui';
import { linearRowButton, upToColumn } from '../controllerLinearNav';
import { takeSteamFocus, takeVerifiedSteamFocus } from '../core/steamFocus';
import { ControllerGrid, gridItemElement } from '../controllerGrid';
import { firstControl, useFocusHandoff } from '../core/focusHandoff';
import { focusLost } from '../core/focusReturn';
import { StoreGamePresentation } from '../core/storeGamePresentation';
import { ownedInSteamLibrary as steamOwns, steamComing } from '../core/steamOwnership';
import { openSteamStorePage } from '../core/steamShotViewer';
import { readSheetAhead } from '../core/storeStageFacts';
import { catalogSheetVerbs } from '../core/catalogSheetVerbs';
import { hereLead, steamInstalled, useCatalogHere } from '../core/catalogHere';
import { useShortcutsHere, useSteamLive } from '../core/storeTilesLive';
import { catalogGameState, versionUnknown } from '../core/catalogGameState';
import { tr, said, count, counted } from '../core/i18n';
import { autoEnrichStoreItem, needsStoreFacts } from '../core/storeMetadataOnDemand';
import { rememberStoreViewport, restoreStoreViewport } from '../core/storeViewport';
import { gx } from '../core/gdLook';
import { oneRowPerGame, plainTitle, sameNamed, tileSteamNumber, tileTitle, yearsApart } from '../core/storeSourceFacts';
import { useTileActions } from '../core/tileActions'; import { openTileMenu } from '../core/tileMenu';
/** Games GameSourceHub refused to GameDeck in this session — their sheet keeps no install button that can only fail. */
const unoffered=new Set<string>();

const PAGE_SIZE = 36;
const RETRY_MS = 3000, RETRY_MAX = 40;
const DEFAULT_CATEGORIES = ['all']; // categories must come from actual indexed metadata, not invented tags
let retainedFocusId = '';
/** « Trier »: the order the player chose, kept from one start of Steam to the next; '' — never chosen — is « Date de sortie » in the
 * list and « Pertinence » in a search. */
const SORT_KEY = 'gamedeck-all-games-sort';
const sortKept = (): string => { try { const v = localStorage.getItem(SORT_KEY) || ''; return ['title', 'installed'].includes(v) ? v : ''; } catch { return ''; } };
const keepSort = (v: string): void => { try { localStorage.setItem(SORT_KEY, v); } catch { /* a private profile: this session only */ } };
/** The order asked of the backend: '' is its own (the installed games first, the closest names in a search). */
export const sortAsked = (sort: string, search: string): string => (sort === 'installed' ? '' : sort || (search ? '' : 'released'));
let saved = { page: 0, search: '', state: 'all', provider: 'all', category: 'all', sort: sortKept() };
// In the panel the filters fold behind one button (« Filtres », with what is chosen), so that the page
// opens on the games; open or folded is kept for the session.
let filtersOpen = false;



/** In a search the games that have a picture come first, the title asked for before all: a card without one is read last. */
export function picturedFirst(rows: Card[], query: string): Card[] {
  const asked = plainTitle(query), last = (g: Card) => !picture(g) && plainTitle(g.title) !== asked;
  return asked && rows.some(last) ? [...rows.filter((g) => !last(g)), ...rows.filter(last)] : rows;
}

/** A page of whole rows: two entries of one game are shown once, so a few more are asked for (SPARE) and the page takes what
 * fills it; `used`: how many entries it took, where the next page starts. */
const SPARE = 6;
export function pageOf(list: Card[], size: number, keep: (rows: Card[]) => Card[] = (rows) => rows): { rows: Card[]; used: number } {
  for (let used = Math.min(size, list.length); ; used++) {
    const rows = oneRowPerGame(keep(list.slice(0, used)));
    if (rows.length >= size || used >= list.length) return { rows, used };
  }
}
/** Where each page seen so far starts, for the search and filters asked (a page not seen: a whole page after the last one). */
let starts = { key: '', at: [0] };
/** Where the pages start for the list a letter leads to: its page opens on that letter, the ones before it are whole. */
let landing = starts;
export const landingAt = (offset: number, size: number): number[] => { const page = Math.ceil(offset / size); return Array.from({ length: page + 1 }, (_, p) => Math.max(0, offset - (page - p) * size)); };
export const startOf = (at: number[], page: number, size: number): number => { const last = Math.min(page, at.length - 1); return at[last] + (page - last) * size; };
/** The same starts once `page` has taken `used` entries. */
export const startsWith = (at: number[], page: number, size: number, used: number): number[] => { const here = Array.from({ length: page + 1 }, (_, p) => startOf(at, p, size)); return [...here, here[page] + used]; };

export function CatalogAlternativeScreen(ctx: any) {
  const language=useSteamLocale() || 'en';
  const { Navigation, ControllerScreen, fullscreen, goBack, header, actionRpc, passiveRpc, library, setSelectedGame, setView, setMsg, refresh, syncCatalogShortcut, refreshCatalogCache } = ctx;
  const [search, setSearch] = useState(() => peekStoreSearch() ?? saved.search);
  const [state, setState] = useState(saved.state);
  const [provider, setProvider] = useState(saved.provider);
  const [category, setCategory] = useState(saved.category);
  const [sort, setSort] = useState(saved.sort);
  // where each letter begins, once asked for this search and these filters
  const [asked, setAsked] = useState<{ of: string; letters: Letters } | null>(null), filtered = JSON.stringify([search, state, provider, category]), letters = asked?.of === filtered ? asked.letters : null;
  // two whole rows of the screen, a page (storeLayout.listPage)
  const places = useStorePages(), size = fullscreen ? places.list.size : PAGE_SIZE;
  const transferOf = tileTransfers(ctx.torrentJobs, ctx.downloads);
  const [categoryOptions, setCategoryOptions] = useState<string[]>(DEFAULT_CATEGORIES);
  const [genresAvailable, setGenresAvailable] = useState<number | null>(null);
  const focused = useRef({ slot: -1, id: '' });
  const known = Array.isArray(ctx.libraryProviders) ? ctx.libraryProviders : Array.isArray(ctx.catalogProviders) ? ctx.catalogProviders : [];
  const providerOptions: string[] = ['all', ...known.filter((v: any, i: number, xs: any[]) => typeof v === 'string' && v && v !== 'all' && xs.indexOf(v) === i)];
  const [page, setPage] = useState(saved.page);
  const [found, setRows] = useState<Card[]>([]);
  const [total, setTotal] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setProblem] = useState(''), [again, setAgain] = useState(false);
  /** What went wrong, in the player's words; `retry`: the install itself failed, the sheet's first action says « Réessayer ». */
  const setError = (text: string, retry = false) => { setProblem(plainProblem(text)); setAgain(!!text && retry); };
  const [preparing, setPreparing] = useState(false);
  const [selected, setSelected] = useState<Card | null>(null);
  const [details, setDetails] = useState<any>(null);
  // the tiles read the Steam game, name and genres of the sheet (steamNumber), and « Installé » for a game the console has
  // through a shortcut of the library (the sheet's « Bibliothèque · Installé »)
  // (asked once the player stopped 1.5 s on a page: pages turned through ask nothing)
  // — the rows of one name at once: two entries of one game are shown once (oneRowPerGame), its sheet has the versions of both
  const alike = useMemo(() => sameNamed(found), [found]);
  const live = useSteamLive(JSON.stringify([page, search, state, provider, category, sort]), passiveRpc, language, selected ? [selected, details] : alike, 1500);
  const query = JSON.stringify([search, state, provider, category, sort, size]);
  if (starts.key !== query) starts = landing.key === query ? landing : { key: query, at: [0] };
  const taken = useMemo(() => pageOf(found, size, (list) => withoutAdult(list, showsAdult(ctx.settings))), [found, live.told, size]);
  const rows = useMemo(() => (fullscreen && !sortAsked(sort, search) ? picturedFirst(taken.rows, search) : taken.rows), [taken]);
  const shown = useRef(page);   // the page `found` is of: the one asked for comes later
  if (shown.current === page && found.length) starts.at = startsWith(starts.at, page, size, taken.used);
  const years = useMemo(() => yearsApart(rows), [rows, live.told]);   // « Resident Evil 2 (2019) » beside another of that name
  const hereIds = useShortcutsHere(rows, (ctx as any).hereReaders);
  const [working, setWorking] = useState(false);
  const [metadataBusy, setMetadataBusy] = useState(false);
  const attemptedAutoMetadata = useRef(new Set<string>());
  const [toolsOpen,setToolsOpen] = useState(false);
  const [filtersShown,setFiltersShown] = useState(filtersOpen);
  const [enrichStatus, setEnrichStatus] = useState('');
  const [enrichRunning, setEnrichRunning] = useState(false);
  const seq = useRef(0);
  const retries = useRef({ count: 0, timer: null as any, kicked: false });
  const selectedRef = useRef<Card | null>(null);
  const lastOpen = useRef({ id: '', at: 0 });
  const gridRef = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLDivElement>(null);   // the full-screen page, there before its games: a press while they are awaited is seen
  useStoreGridResume(fullscreen ? box : gridRef,!!ctx.storeMode,retainedFocusId);
  const restoreFocus = useRef(false);
  // A change signalled while a sheet is open is replayed once on return to the grid.
  const staleGrid = useRef(false);
  const detailBackRef = useRef<HTMLDivElement>(null), installArrivedAt = useRef(0);
  /** The first action of the sheet takes the focus (Install, or « Retour » when nothing is offered); an A pressed in
   * the 500 ms after it arrived is the one that opened the game, and opens nothing. */
  const firstAction = () => { const el = (detailBackRef.current?.querySelector<HTMLElement>('[data-gd-sheet-main]') || firstControl(detailBackRef.current)); if (el) installArrivedAt.current = Date.now(); return el; };
  const handoff = useFocusHandoff();
  // No game for this search: the tile that had the focus is gone, the way out takes it — never from the field a name is being written in
  useLayoutEffect(() => { if (fullscreen && !rows.length && !pending) handoff(() => { const el = box.current?.querySelector('[data-gd-store-list-empty]'); return el && focusLost(el.ownerDocument) ? firstControl(el) : null; }); }, [rows, pending]);
  const pages = page + 1 + Math.ceil(Math.max(0, total - startOf(starts.at, page + 1, size)) / size);
  const viewportKey = JSON.stringify([page,search,state,provider,category,sort]);
  const restoredKey = useRef('');
  useEffect(() => {
    const initialQuery=consumeStoreSearch();
    if(initialQuery!==null){setSearch(initialQuery);setPage(0);setState('all');setProvider('all');setCategory('all');setSort(sortKept());}
    const searched = (event: any) => { const query=consumeStoreSearch() ?? String(event?.detail?.query || ''); setSearch(query);setPage(0);setState('all');setProvider('all');setCategory('all');setSort(sortKept()); };
    window.addEventListener('gamedeck-store-search',searched);
    return () => window.removeEventListener('gamedeck-store-search',searched);
  }, []);
  const stopRetry = () => { if (retries.current.timer) { clearTimeout(retries.current.timer); retries.current.timer = null; } };
  const request = async (p: number, q: string, s: string, sourceId: string, genre: string) => {
    const token = ++seq.current, order = sortAsked(sort, q);
    stopRetry();
    setPending(true);
    try {
      const data = await passiveRpc('get_catalog_browse_page', [q, startOf(starts.at, p, size), size + SPARE, s, true, sourceId, genre, ...(order ? [order] : [])], 30000);
      if (token !== seq.current) return;
      if (!data?.ok) {
        const waiting = data?.retryable || data?.index_ready === false;
        if (waiting && retries.current.count < RETRY_MAX) {
          // The local index is rebuilt in the background after a catalogue change: ask
          // the usual Steam-side cache refresh once (it schedules the build), then retry.
          if (!retries.current.kicked && refreshCatalogCache) { retries.current.kicked = true; void Promise.resolve(refreshCatalogCache()).catch(() => {}); }
          retries.current.count++;
          setPreparing(true); setError('');
          retries.current.timer = setTimeout(() => { if (token === seq.current) void request(p, q, s, sourceId, genre); }, RETRY_MS);
          return;
        }
        setPreparing(false); setRows([]); setTotal(0);
        setError(data?.error || tr('Index catalogue inaccessible','Catalog index unreachable'));
        return;
      }
      retries.current.count = 0; setPreparing(false);
      setError('');
      const count = Math.max(0, Number(data.total || 0));
      shown.current = p;
      setRows(Array.isArray(data.items) ? data.items : []);
      setTotal(count);
      if (p > 0 && startOf(starts.at, p, size) >= count) { starts.at = [0]; setPage(Math.max(0, Math.ceil(count / size) - 1)); }
      // A shorter last page that removes the focused slot is handled by ControllerGrid.
    } catch (_e) {
      if (token === seq.current) { setPreparing(false); setError(tr('Le Catalogue n’a pas répondu','The Catalog did not answer')); }
    } finally {
      if (token === seq.current) setPending(false);
    }
  };
  const typed = useRef(search);   // only letters being typed are waited for: neither the page's opening nor the next page of results
  useEffect(() => {
    retries.current.count = 0;
    const typing = search && typed.current !== search; typed.current = search;
    const id = setTimeout(() => { void request(page, search, state, provider, category); }, typing ? 350 : 0);
    return () => { clearTimeout(id); ++seq.current; stopRetry(); };
  }, [page, search, state, provider, category, sort, size]);
  // a screen of another size holds more or fewer games a page: the first one stays on the page shown
  const sized = useRef(size);
  useEffect(() => { const was = sized.current; sized.current = size; if (was !== size) setPage(p => Math.floor((p * was) / size)); }, [size]);
  useEffect(() => { saved = { page, search, state, provider, category, sort }; }, [page, search, state, provider, category, sort]);
  // Refresh only the current lightweight page after the existing Steam/GameDeck
  // cache signals a change. Throttled: a burst of media/metadata events must not
  // become repeated SQLite scans.
  // A change inside the ten seconds is read once at their end, not dropped: the end of a transfer that came just after
  // another announcement left its tile at « not installed ».
  useEffect(() => {
    let last = 0, later: ReturnType<typeof setTimeout> | undefined;
    const run = () => {
      later = undefined;
      if (selectedRef.current) { staleGrid.current = true; return; }
      last = Date.now();
      void request(page, search, state, provider, category);
    };
    const updated = (event: Event) => {
      const detail = (event as CustomEvent).detail;
      if (removalReason(detail?.reason)) setRows(previous => patchInstalled(previous, String(detail?.id || ''), false));
      if (selectedRef.current) { staleGrid.current = true; return; }
      const wait = last + 10000 - Date.now();
      if (wait > 0) { if (!later) later = setTimeout(run, wait); return; }
      run();
    };
    window.addEventListener('gamedeck-catalog-changed', updated);
    return () => { clearTimeout(later); window.removeEventListener('gamedeck-catalog-changed', updated); };
  }, [page, search, state, provider, category, sort, size]);
  // Restore scroll after the paged grid has mounted. Only the current filter page
  // is restored; changing filters never jumps to a different result set.
  useEffect(() => {
    if (selected || !rows.length || restoredKey.current === viewportKey) return;
    restoredKey.current = viewportKey;
    const id = setTimeout(() => restoreStoreViewport('local', viewportKey, gridRef.current), 35);
    return () => clearTimeout(id);
  }, [selected, rows, viewportKey]);
  // B from a game's sheet: the tile opened takes the focus in the very commit that draws the grid again — before Steam gives it
  // for a moment to the rail's line « Tous les jeux » (Découvrir's way: straight to the tile, never by the rail)
  useLayoutEffect(() => {
    if (selected || !restoreFocus.current || !rows.length) return;
    const el = gridItemElement(gridRef.current, tileToReturnTo(rows, { id: retainedFocusId, slot: focused.current.slot }));
    if (el && takeVerifiedSteamFocus(el)) restoreFocus.current = false;
  }, [selected]);
  // Back from a game: once the grid is mounted again, focus the game that was opened (when the commit above could not yet) —
  // asked again if the rows change first.
  useEffect(() => selected ? undefined : scheduleTileReturn(restoreFocus, rows, { id: retainedFocusId, slot: focused.current.slot },
    (slot) => { const el = gridItemElement(gridRef.current, slot); if (el) takeVerifiedSteamFocus(el); }), [selected, rows]);
  useEffect(() => { let live = true; void passiveRpc('get_catalog_browse_facets', [], 20000).then((r:any) => { if (!live || !r?.ok) return; const values = Array.isArray(r.genres) ? r.genres.filter((x:any) => typeof x === 'string' && x.trim()) : []; setCategoryOptions(['all', ...values]); setGenresAvailable(Number(r.total_with_genres || 0)); if (category !== 'all' && !values.some((x:string) => x.toLowerCase() === category.toLowerCase())) setCategory('all'); }).catch(()=>{}); return () => { live = false; }; }, []);
  // a name written looks everywhere: the genre chosen before is not kept in silence; one chosen for this search stays while it is refined
  // — and a letter's order by name is no order chosen for it
  const resetQuery = (next: string) => { if (next && !search) { setCategory('all'); setProvider('all'); setState('all'); setSort(sortKept()); } setPage(0); setSearch(next); };
  const turnPage = (d: number) => { if (!selectedRef.current) setPage((cur: number) => Math.max(0, Math.min(pages - 1, cur + d))); };
  useEffect(() => {
    const id = String(selected?.id || '');
    if (!id || details?.id !== id || !needsStoreFacts(details) || attemptedAutoMetadata.current.has(id) || ctx.settings?.external_metadata === false) return;
    attemptedAutoMetadata.current.add(id);
    let live = true;
    void (async () => {
      const result = await autoEnrichStoreItem(passiveRpc, id).catch(() => null);
      if (!live || !result?.ok || result?.already || selectedRef.current?.id !== id) return;
      const newer = await passiveRpc('get_catalog_entry', [id], 20000).catch(() => null);
      if (live && newer?.id === id && selectedRef.current?.id === id) setDetails(newer);
      if (live) window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed', { detail: { id, reason: 'auto-metadata' } }));
    })();
    return () => { live = false; };
  }, [selected?.id, details?.id]);
  const close = () => {
    under.current = []; selectedRef.current = null; restoreFocus.current = true; setSelected(null); setDetails(null); setError('');
    if (staleGrid.current) { staleGrid.current = false; void request(page, search, state, provider, category); }
  };
  /** The sheets under this one (another version, a game of the same name): B goes back to the last. */
  const under = useRef<Card[]>([]), onTile = useRef('');
  const openOver = (row: Card) => { if (selectedRef.current) { if (!under.current.length) onTile.current = retainedFocusId; under.current.push(selectedRef.current); } void open(row); };
  const back = () => { const was = under.current.pop(); if (!was) { close(); return; } void open(was); if (!under.current.length) retainedFocusId = onTile.current; };
  const refreshFacets = async () => { const r = await passiveRpc('get_catalog_browse_facets', [], 20000).catch(() => null); if (r?.ok) { const values = Array.isArray(r.genres) ? r.genres.filter((x:any) => typeof x === 'string' && x.trim()) : []; setCategoryOptions(['all',...values]); setGenresAvailable(Number(r.total_with_genres || 0)); } };
  const enrichOne = async () => {
    const target = selectedRef.current;
    if (!target || metadataBusy) return;
    setMetadataBusy(true);
    try {
      const why = await refreshFacts(target.id, ctx, () => selectedRef.current?.id === target.id, setDetails);
      setError(why); if (!why) await refreshFacets();
    } finally { setMetadataBusy(false); }
  };
  const enrichBatch = async () => {
    if (enrichRunning) return;
    const res = await actionRpc('start_catalog_enrich_job', [100], tr('Compléments du catalogue','Completing the catalog'), 15000);
    if (!res?.ok) { setEnrichStatus(res?.error || tr('Enrichissement impossible','Enrichment failed')); return; }
    setEnrichRunning(true);
    setEnrichStatus(tr('Enrichissement de 100 fiches au maximum, Steam puis IGDB/PCGamingWiki si nécessaire.','Enriching at most 100 pages, Steam then IGDB/PCGamingWiki if needed.'));
  };
  useEffect(() => {
    if (!enrichRunning || selectedRef.current) return;
    let disposed = false;
    const timer = setInterval(() => { void (async () => {
      const result = await passiveRpc('get_catalog_jobs', [], 10000).catch(() => null);
      if (disposed) return;
      const job = result?.enrich || {};
      if (['done','error','interrupted'].includes(job.phase)) {
        setEnrichRunning(false);
        setEnrichStatus(tr(`Terminé : ${job.enriched || 0} ${(job.enriched || 0)>1?'enrichis':'enrichi'}, ${job.failed || 0} ${(job.failed || 0)>1?'échecs':'échec'}`,`Done: ${job.enriched || 0} enriched, ${job.failed || 0} ${(job.failed || 0)>1?'failures':'failure'}`));
        void refreshFacets(); window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed', { detail: { reason: 'metadata' } }));
      } else if (job.phase === 'running') setEnrichStatus(tr(`${job.done || 0}/${job.total || 0} fiches analysées · ${job.current || ''}`,`${job.done || 0}/${job.total || 0} pages analysed · ${job.current || ''}`));
    })(); }, 5000);
    return () => { disposed = true; clearInterval(timer); };
  }, [enrichRunning, selected]);
  // Back from a game started on its page (core/playReturn): that page opens again, once
  useEffect(() => { const card = ctx.storeMode ? (ctx as any).playReturn?.take?.('catalog-alternative') : null; if (card) void open(card); }, []);
  const open = async (g: Card) => {
    const now = Date.now();
    // onActivate and onOKButton can both report one A press.
    if (lastOpen.current.id === g.id && now - lastOpen.current.at < 500) return;
    lastOpen.current = { id: g.id, at: now };
    retainedFocusId = g.id;
    rememberStoreViewport('local', viewportKey, gridRef.current, g.id, focused.current.slot);
    handoff(firstAction);
    selectedRef.current = g; setSelected(g); setDetails(null); setError('');
    // On-demand ONLY; browsing a cover never causes GameSourceHub or Steam API calls.
    const item = await actionRpc('get_catalog_entry', [g.id], tr('Fiche du jeu','Game details'), 20000).catch(() => null);
    if (selectedRef.current?.id !== g.id) return;
    setDetails(item?.id === g.id ? item : false);
    if (item?.id === g.id && !!item.installed !== !!g.installed) staleGrid.current = true;
  };
  const openInstalled = async () => {
    const selection=selectedRef.current?.id,entry=details||selected;
    const id = String(entry?.installed_game_id || '');
    let x = (library || []).find((v: any) => String(v?.id) === id);
    if (!x && id) {
      const result = await actionRpc('get_game', [id], tr('Jeu local','Local game'), 10000);
      if (result?.id) x = result;
    }
    if (x) { if(ctx.storeMode){
      if(selectedRef.current?.id!==selection)return;
      setWorking(true);
      try{
        const destination=await resolveInstalledStoreRoute(x,entry,syncCatalogShortcut);
        if(selectedRef.current?.id!==selection)return;
        if(destination.ok&&destination.route)Navigation.Navigate(destination.route);else setError(destination.error||tr('Page du jeu indisponible','Game page unavailable'));
      }finally{if(selectedRef.current?.id===selection)setWorking(false);}
      return;
    }setSelectedGame(x); setView('game:' + x.id); }
    else setMsg(said.warn(tr('Installation locale introuvable ; vérifier le stockage','Local install not found; check the storage')));
  };
  const shownEntry: any = details && details.id === selected?.id ? details : selected;
  const { play, setAside, forget, pickVersion } = catalogSheetActs({ entry: shownEntry, working, setWorking, setError, ctx, still: () => selectedRef.current?.id === shownEntry?.id,
    show: (fresh, gone) => { staleGrid.current = true; if (gone) setRows(previous => patchInstalled(previous, String(shownEntry.id), false)); if (fresh) setDetails(fresh); },
    played: () => { if (selectedRef.current) (ctx as any).playReturn?.here?.(Number(shownEntry.steam_appid), 'catalog-alternative', selectedRef.current); } });
  const activity = storeGameActivity(details?.id || (selected as any)?.id, ctx.torrentJobs, ctx.downloads);
  const { busyLabel, setPhase } = useInstallPhase();
  const install = async () => {
    const fresh = details && details.id === selectedRef.current?.id ? details : null;
    if (activity && activity.blocksInstall !== false && (!(fresh || selected)?.installed || filesGone(fresh || selected))) { focusTransferRow(activity.id); setView('downloads'); return; }
    const target = selectedRef.current;
    if (!target || working) return;
    // The previous refusal is hidden while the chooser is open (it stayed under another release's dialog); cancelling brings it back.
    const previous = error; setWorking(true); setError('');
    try {
      const item = details?.id === target.id ? details : await actionRpc('get_catalog_entry', [target.id], tr('Fiche du jeu','Game details'), 20000);
      if (selectedRef.current?.id !== target.id) return;
      if (!item?.id || item.id !== target.id) { setError(tr('Jeu introuvable','Game not found')); return; }
      const gone = filesGone(item);
      if (item.installed && !gone) { await openInstalled(); return; }
      const releases = await actionRpc('get_catalog_release_choices', [item.id], tr('Versions publiées','Published versions'), 45000);
      if(releaseListError(releases)){if(releases?.code===NOT_OFFERED){unoffered.add(target.id);handoff(firstAction);}setError(releaseListError(releases),releases?.code!==NOT_OFFERED);return;}
      const sources = releases?.ok && Array.isArray(releases.items) ? releases.items : (Array.isArray(item.sources) ? item.sources : []);
      if (!sources.length) { setError(emptyReleaseList(releases,tr('Aucune source installable','No installable source'))); return; }
      const dialogs = await import('../steamLike');
      const choice = await dialogs.openInstallDialog(String(item.title || target.title), sources, 0, Number(item.steam_appid || item.store_appid || 0), String(item.installed_version || ''), item);
      if (!choice) { const reason = dialogs.takeInstallDialogError(); setError(reason || previous, !!reason || again); return; }
      const picked = choice.source || sources[Math.min(Math.max(0, Number(choice.sourceIndex || 0)), sources.length - 1)];
      if (!picked) { setError(previous, again); return; }
      const opts: any = withReleaseContext({},picked,choice.downloadOnly);
      if (choice.variantId) opts.variant_id = String(choice.variantId);
      if (choice.installRoot && !choice.isDefault) opts.install_root = String(choice.installRoot);
      setError(''); if (gone) { const why = await clearGone(item.installed_game_id, actionRpc); if (why) { setError(why); return; } }
      setMsg(tr(`Démarrage de ${item.title || target.title}…`,`Starting ${item.title || target.title}…`)); setPhase('install');
      const result = await actionRpc('install_catalog', [item.id, String(picked.provider || ''), String(picked.id || ''), opts], tr('Installation','Installing'), 1800000);
      if (result?.queued) { setMsg(said.ok(tr('Téléchargement ajouté · suivi dans Téléchargements','Download added · follow it in Downloads'))); focusTransferRow(result.job_id); setView('downloads'); void Promise.resolve(refresh?.()).catch(() => {}); return; }   // Downloads first: it reads its transfers on arrival
      if (!result?.ok) { setError(String(result?.error || tr('Installation impossible','Install failed')), true); return; }
      setPhase('steam');
      const fresh = await actionRpc('get_catalog_entry', [item.id], tr('Catalogue','Catalog'), 15000);
      const steam = fresh?.id && syncCatalogShortcut && !opts.trial ? await syncCatalogShortcut(fresh, true) : null;
      if (refreshCatalogCache) await refreshCatalogCache();
      if (refresh) await refresh();
      setMsg(steam?.ok ? said.ok(tr('Installé et ajouté à Steam','Installed and added to Steam')) : said.ok(tr(`Installé${steam?.error ? ' · synchronisation Steam : ' + steam.error : ''}`,`Installed${steam?.error ? ' · Steam sync: ' + steam.error : ''}`)));
      setRows(previous => patchInstalled(previous, String(item.id), true, String(fresh?.installed_game_id || '')));
      const now = fresh?.id ? fresh : { ...item, installed: true, installed_game_id: result.game?.id };
      if (selectedRef.current?.id === target.id) {
        // The sheet stays, « Jouer » in the place of « Installer » and under the focus — a player reading further down keeps theirs
        const verbs = detailBackRef.current, held = !verbs || !!verbs.querySelector('.gpfocus') || focusLost(verbs.ownerDocument);
        staleGrid.current = true; setDetails(now); if (held) handoff(firstAction);
      } else {   // gone from the sheet meanwhile: the « installed » moment waits in the Catalogue
        try { window.dispatchEvent(new CustomEvent('gamedeck-installed', { detail: now })); } catch { /* no window in a bench */ }
        void request(page, search, state, provider, category);
      }
    } finally { setWorking(false); setPhase(''); }
  };

  // The grid row may predate an install/uninstall made elsewhere (QAM, Steam page).
  // Once the fresh entry for this game is loaded it is authoritative.
  const installed = details && details.id === selected?.id ? !!details.installed : !!selected?.installed;
  const linkPending = !!ctx.storeMode && installed && details === null;
  const current: any = { ...(selected || {}), ...(details && details.id === selected?.id ? details : {}) };
  // ONE sheet of the Catalogue, the Selection's (catalogSheetVerbs): the same verbs and words wherever it opens
  // the console has the game already by another way (installed by Steam, a shortcut of the library): « Jouer », as Découvrir
  const here = useCatalogHere(selected ? current : null, (ctx as any).hereReaders);
  const coming = !installed && !here && steamComing(tileSteamNumber(current)), steamOwned = coming || (!installed && !here && steamOwns(tileSteamNumber(current)));
  const playHere = () => { if (here) playThere(here.app, current.title, ctx); };
  const similarGenre = String((Array.isArray(current.genres) ? current.genres : []).find((g: any) => typeof g === 'string' && categoryOptions.some((c) => c.toLowerCase() === g.toLowerCase())) || '');
  const similarGames = () => { const g = categoryOptions.find((c) => c.toLowerCase() === similarGenre.toLowerCase()); if (!g) return; saved={...saved,page:0,category:g}; setPage(0); setCategory(g); close(); };
  const isHere = (g: Card) => hereIds.has(g.id) || steamInstalled(tileSteamNumber(g));
  const playCard = (g: Card) => playTile(g, ctx, () => passiveRpc('get_catalog_entry', [g.id], 15000), () => open(g));
  const find = useRef(() => { const input = box.current?.querySelector<HTMLElement>('[data-gd-store-search] input'); if (input) takeSteamFocus(input); }).current;
  // X « Installer »: the sheet opens and asks its install question, as A on its own button would
  const wish = useRef(''), ahead = useRef<any>(null);
  useEffect(() => () => clearTimeout(ahead.current), []);
  useEffect(() => {
    if (!wish.current || !selected || details === null) return;
    const asked = wish.current; wish.current = '';
    if (asked === selected.id && details?.id === asked && !details.installed && !steamOwns(tileSteamNumber(details))) void install();
  }, [selected?.id, details]);
  const actions = useTileActions({ menu: (g, slot, shelf, root, at) => { const place = actions(shelf, slot, root);
    openTileMenu({ name: tileTitle(g, String(language).startsWith('fr')), verb: tileVerb(g, isHere(g), transferOf(g)?.percent).word, act: () => place.act(g), open: () => place.open(g) }, at); }, open: (x) => { wish.current = ''; under.current = []; void open(x); }, act: (g) => {
    const transfer = transferOf(g), verb = tileVerb(g, isHere(g), transfer?.percent).id;
    if (verb === 'transfer') { focusTransferRow(transfer!.id); setView('downloads'); } else if (verb === 'play') void playCard(g); else if (verb === 'store') openSteamStorePage(tileSteamNumber(g), document.activeElement); else if (verb === 'library') ctx.Navigation?.Navigate?.(`/library/app/${tileSteamNumber(g)}`); else { void open(g); wish.current = g.id; }
  }, focused: (s, id) => { retainedFocusId = id; clearTimeout(ahead.current); const g = fullscreen ? rows.find((x) => x.id === id) : undefined; if (g) ahead.current = readSheetAhead(g, String(language).startsWith('fr'), passiveRpc); focused.current = { slot: s, id }; rememberStoreViewport('local', viewportKey, gridRef.current, id, s); } });
  if (selected) return <ControllerScreen sheet key={`catalog-alt-detail-${selected.id}`} onBack={back} fullscreen={fullscreen}>
    <StoreGamePresentation key={selected.id} game={selected} enriched={details || undefined} state={catalogGameState({...selected,...(details||{}),installed})} activity={activity} trailer={ctx.settings?.game_trailer === true} onClose={fullscreen ? back : undefined}
      entries={{ call: passiveRpc, open: openOver }} refresh={{ busy: metadataBusy, run: () => void enrichOne() }} steamIsMain={steamOwned || here?.by === 'steam'}
      hereBy={here?.by} hereLine={here && !installed ? hereLead(here, tr(true, false)) : undefined}
      verbsRef={detailBackRef} verbs={catalogSheetVerbs({ installed, linkPending, working, busyLabel, activity, steamOwned, here: here?.by, unoffered: unoffered.has(selected.id), gone: filesGone(current), coming, again, similar: !!similarGenre, version_unknown: versionUnknown(current),
        update_available: !!current.update_available, update_version: String(current.update_version || ''), update_declined: String(current.update_declined || '') },
        { play: () => void play(), install: () => void install(), openInstalled: () => void openInstalled(), setAside: () => void setAside(), pickVersion: () => void pickVersion(), forget: () => void forget(), similar: similarGames, back: close,
          openSteam: () => { const id = tileSteamNumber(current); if (id > 0) ctx.Navigation?.Navigate?.(`/library/app/${id}`); else void openInstalled(); },
          transfer: () => { if (activity) { focusTransferRow(activity.id); setView('downloads'); } }, playHere, openHere: () => { if (here) ctx.Navigation?.Navigate?.(`/library/app/${here.app}`); } })}
      notes={<>
        {selected.identity_unreliable && <p>{tr('Identité incertaine : vérifier le jeu et la source avant l’installation.','Uncertain identity: check the game and the source before installing.')}</p>}
        {error && <p role="alert">{error}</p>}
        {!error && !installed && unoffered.has(selected.id) && <p role="status">{notOfferedText(null)}</p>}
      </>} />
  </ControllerScreen>;

  const retained = rows.findIndex((g) => g.id === retainedFocusId);
  const tile = (g: Card, slot: number) => { const acts = actions('grid', slot, () => gridRef.current); return <Tile language={language} here={isHere(g)} told={live.told} near={live.near} year={years.get(g.id)} key={`slot-${slot}`} slot={slot} game={g}
    installing={transferOf(g)?.percent} act={fullscreen ? acts.act : undefined} find={fullscreen ? find : undefined} options={fullscreen ? acts.menu : undefined} preferred={slot === retained} open={acts.open} focus={acts.focus} />; };
  // kept at once: Steam may unmount the panel under its menu before the next drawing
  const choose = (name: 'state' | 'provider' | 'category' | 'sort', set: (value: string) => void) => (value: string) => { saved = { ...saved, page: 0, [name]: value }; setPage(0); set(value); };
  const filters: StoreFilter[] = [
    { id: 'genre', label: 'Genre', value: category, all: 'all', choose: choose('category', setCategory), options: categoryOptions.map((data) => ({ data, label: data === 'all' ? (categoryOptions.length > 1 ? tr('Tous les genres','All genres') : tr('Aucun genre renseigné','No genre given')) : gameTaxonomyLabels([data],'genres',language)[0] })) },
    { id: 'source', label: 'Source', value: provider, all: 'all', choose: choose('provider', setProvider), options: providerOptions.map((data) => ({ data, label: data === 'all' ? tr('Toutes les sources','All sources') : providerLabel(data, ctx.providers) })) },
    { id: 'state', label: tr('État','State'), value: state, all: 'all', choose: choose('state', setState), options: [{ data: 'all', label: tr('Tous les jeux','All games') }, { data: 'installed', label: tr('Installés','Installed') }, { data: 'available', label: tr('Non installés','Not installed') }] }];
  const byDate = { data: search ? 'released' : '', label: tr('Date de sortie','Release date') }, byName = { data: 'title', label: tr('Nom','Name') };
  const sorting: StoreFilter = { id: 'sort', label: tr('Trier','Sort'), value: search && sort === 'installed' ? '' : !search && sort === 'released' ? '' : sort, all: '', choose: (v) => { keepSort(v); choose('sort', setSort)(v); },
    options: search ? [{ data: '', label: tr('Pertinence','Relevance') }, byDate, byName] : [byDate, byName, { data: 'installed', label: tr('Installés d’abord','Installed first') }] };
  /** « Aller à la lettre »: the list by name, its page opened on that letter's first game, which takes the focus. */
  const goTo = (offset: number) => {
    const at = landingAt(offset, size), p = at.length - 1;
    landing = { key: JSON.stringify([search, state, provider, category, 'title', size]), at }; if (starts.key === landing.key) starts = landing;
    saved = { ...saved, page: p, sort: 'title' }; retainedFocusId = ''; setRows([]); setPending(true); setSort('title'); setPage(p);
    if (sort === 'title' && page === p) void request(p, search, state, provider, category);
    handoff(() => gridItemElement(gridRef.current, 0), () => !!box.current?.querySelector('[data-gd-store-letter].gpfocus, [data-gd-store-letter]:focus'));
  };
  const toLetter = async (button: Element | null) => {
    const r = await passiveRpc('get_catalog_browse_letters', [search, state, true, provider, category], 15000).catch(() => null);
    if (!r?.ok) { setMsg(said.error(r?.error || tr('Le Catalogue n’a pas répondu','The Catalog did not answer'))); return; }
    setAsked({ of: filtered, letters: r.letters });
    openLetters({ letters: r.letters, named: sort === 'title', here: sort === 'title' ? letterAt(r.letters, startOf(starts.at, page, size)) : '', go: goTo }, button);
  };
  const clear = () => { setPage(0); setCategory('all'); setProvider('all'); setState('all'); };
  /** The button goes with its sentence: the first game that comes back takes the focus. */
  const wayOut = (go: () => void) => { let once = false; handoff(() => { const el = once ? null : gridItemElement(gridRef.current, 0); once = !!el; return el; }); go(); };
  if (fullscreen) {
    const tools: StoreListTools = { search, onSearch: resetQuery, onEnter: () => { const el = gridItemElement(gridRef.current, 0); if (el) takeSteamFocus(el); }, filters, clear,
      sort: sorting, toLetter: total > size || sort === 'title' ? (b) => void toLetter(b) : undefined, letter: sort === 'title' && letters ? letterAt(letters, startOf(starts.at, page, size)) : '' };
    const asked = search.trim().slice(0, 60), one = pages > 1;
    return <ControllerScreen key="catalog-alt-grid" onBack={goBack} fullscreen onTrigger={one ? turnPage : undefined} triggerHint={one ? 'Page' : undefined}>
      <StoreListPage boxRef={box}><StoreListBar tools={tools} said={preparing ? tr('Préparation du catalogue…','Preparing the catalog…') : error || (pending && !rows.length) ? '' : listSaid(page, pages, total)} />
        <StoreListGrid games={rows} gridRef={gridRef} renderTile={tile} turn={turnPage} more={page + 1 < pages} first={!page} waiting={!error && (pending || preparing)} stamp={found}
          empty={error ? <StoreEmpty title={tr('Le Catalogue ne répond pas','The Catalog is not answering')} hint={error}><StoreAction className="gd-primary-install" onClick={() => void request(page, search, state, provider, category)}>{tr('Réessayer','Try again')}</StoreAction></StoreEmpty>
            : <StoreEmpty title={asked ? tr(`Aucun jeu trouvé pour « ${asked} »`,`No game found for “${asked}”`) : tr('Aucun jeu pour ces filtres','No game for these filters')} hint={asked ? tr('Essayer un autre titre, ou moins de mots.','Try another title, or fewer words.') : emptyLocalResult('')}>
                {filters.some((f) => f.value !== f.all) ? <StoreAction onClick={() => wayOut(clear)}>{tr('Tout effacer','Clear all')}</StoreAction> : asked ? <StoreAction onClick={() => wayOut(() => resetQuery(''))}>{tr('Effacer la recherche','Clear the search')}</StoreAction> : null}</StoreEmpty>} />
      </StoreListPage></ControllerScreen>;
  }

  // ---- the Quick Access panel
  return <ControllerScreen key="catalog-alt-grid" onBack={goBack}
    onTrigger={turnPage} triggerHint={tr(`Page ${count(page + 1)} sur ${count(pages)}`,`Page ${count(page + 1)} of ${count(pages)}`)}>
    {header(tr('Tous les jeux','All games'))}
    <PanelSection title={tr('Catalogue','Catalog')}><PanelSectionRow><ButtonItem layout="below" onClick={() => openFullscreenStore(() => setMsg(tr('Catalogue plein écran indisponible sur cette version de Steam','The full-screen Catalog is not available on this Steam version')))}>🛍 {tr('Ouvrir le Catalogue en plein écran','Open the Catalog full screen')}</ButtonItem></PanelSectionRow></PanelSection>
    <section data-gd-store-catalog-toolbar><StoreFilterStyles/>
      <TextField spellCheck={false} label={tr("Rechercher un jeu","Search for a game")} value={search} onChange={(e: any) => resetQuery(String(e.target.value))} />
      {(()=>{const chosen=filtersSummary(state,provider,category,{state:v=>v==='installed'?tr('Installés','Installed'):tr('Non installés','Not installed'),provider:v=>providerLabel(v,ctx.providers),category:v=>gameTaxonomyLabels([v],'genres',language)[0]||v});
        return <Focusable flow-children="row" style={{display:'flex',gap:10,alignItems:'center',flexWrap:'wrap',marginBottom:filtersShown?8:0}}>
          <StoreAction data-gd-filters-toggle aria-expanded={filtersShown} style={{width:'auto',minWidth:0,padding:'8px 18px'}} onClick={()=>{filtersOpen=!filtersShown;setFiltersShown(filtersOpen);}}>
            {filtersShown?tr('Masquer les filtres','Hide the filters'):tr('Filtres','Filters')}{!filtersShown&&chosen?` · ${chosen}`:''}
          </StoreAction>
        </Focusable>;})()}
      {filtersShown && <ControllerGrid items={[...filters.filter(f=>f.id!=='source'||providerOptions.length>1), sorting, null]}
        minItemWidth={160} maxColumns={4} fallbackColumns={1} gap={10} renderItem={f=> f ? <StoreFilterControl key={f.id} label={f.id==='state'?tr("Afficher","Show"):f.label} value={f.value} options={f.options} onChange={f.choose}/>
        :<StoreAction key="tools" data-gd-filter-action aria-expanded={toolsOpen} onClick={()=>setToolsOpen(value=>!value)}>{toolsOpen?tr('Masquer les outils','Hide the tools'):tr('Outils du catalogue','Catalog tools')}</StoreAction>
      }/>}
      {toolsOpen && <div data-gd-store-tools>
        <p>{tr('Compléter les fiches et retrouver les sélections du catalogue en ligne.','Complete the pages and find the online catalog’s selections.')}</p>
        <StoreAction onClick={() => setView('catalog-discovery')}>{tr('Ouvrir la Sélection','Open the Selection')}</StoreAction>
        <StoreAction aria-disabled={enrichRunning || undefined} onClick={() => void enrichBatch()}>{tr('Enrichir 100 fiches manquantes (Steam + hors Steam)','Enrich 100 missing pages (Steam + non-Steam)')}</StoreAction>
        {genresAvailable === 0 && <p>{tr('Les genres du catalogue local ne sont pas encore renseignés. Compléter les fiches dans le catalogue en ligne puis synchroniser, ou utiliser un lot local limité.','The local catalog’s genres are not given yet. Complete the pages in the online catalog, then sync, or use a limited local batch.')}</p>}
      </div>}
      {enrichStatus && <p role="status" style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.8}}>{enrichStatus}</p>}
    </section>
    <PanelSection title={`${counted(total,'jeu','jeux','game','games')} · ${tr(`page ${count(page + 1)} sur ${count(pages)}`,`page ${count(page + 1)} of ${count(pages)}`)}${pending || preparing ? tr(' · chargement…',' · loading…') : ''}`}>
      {preparing && <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.8}}>{tr('Préparation de l’index local du catalogue… la page s’affichera toute seule.','Preparing the catalog’s local index… the page will show by itself.')}</div></PanelSectionRow>}
      {error && <PanelSectionRow><div style={{color:gx.error,fontSize:'var(--gd-fs-meta,13px)'}}>{error}</div></PanelSectionRow>}
      {!error && !preparing && rows.length === 0 && !pending && <PanelSectionRow>{emptyLocalResult(search)}</PanelSectionRow>}
      <ControllerGrid gridRef={gridRef} items={rows} minItemWidth={135} maxColumns={6} gap={14} fallbackColumns={2} preferredFocus={retained >= 0} style={{padding:'6px 0'}} renderItem={tile} />
      {/* ▲ from « Précédent » · « Suivant » goes back to the column the player came down from; one page: no buttons that do nothing */}
      {pages > 1 && <PanelSectionRow><Focusable data-gd-store-pager flow-children="row" onButtonDown={(evt:any)=>{if(!upToColumn(()=>gridRef.current,()=>focused.current.slot)(evt))linearRowButton(evt);}} navEntryPreferPosition={4 as any} style={{display:'flex',gap:8,alignItems:'center',justifyContent:'center'}}>
        <StoreAction aria-disabled={page === 0 || undefined} preferredFocus={page+1>=pages && page>0} style={page===0?{opacity:.45}:undefined} onClick={() => turnPage(-1)}>{tr('Précédent','Previous')}</StoreAction>
        <span style={{fontSize:'var(--gd-fs-meta,13px)'}}> {page+1} / {pages} </span>
        <StoreAction aria-disabled={page+1>=pages || undefined} preferredFocus={page+1<pages} style={page+1>=pages?{opacity:.45}:undefined} onClick={() => turnPage(1)}>{tr('Suivant','Next')}</StoreAction>
      </Focusable></PanelSectionRow>}
    </PanelSection>
  </ControllerScreen>;
}

/** Screen wrapper for the controller smoke harness; React owns component hooks. */
export function renderCatalogAlternative(ctx: ScreenCtx) { return <CatalogAlternativeScreen {...ctx} />; }
