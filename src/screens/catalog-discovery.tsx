import type { ScreenCtx } from '../app';
import { discoveryNav } from '../core/discoveryNav';
import { forgetHome, keepHome, keptHome, keptHomeFresh } from '../core/discoveryHomeKept';
import { useKept } from '../core/keptState';
import { focusTransferRow, requestStoreContentFocus } from '../core/storeEntryFocus';
import {StoreFilterControl,StoreFilterStyles} from '../core/storeFilterControl';
import { listSaid, StoreEmpty, StoreListBar, StoreListGrid, StoreListPage, type StoreFilter, type StoreListTools } from '../core/storeList';
import { shelfMargins, useStorePages } from '../core/storePage';
import { fullShelves, ShelfWaiting, ShelvesFoot, StorePart, StoreParts, StoreShelf } from '../core/storeShelf';
import { StageWaiting, StoreStage } from '../core/storeStage';
import { createStageFocus, stageFactsKnown, type StageGame } from '../core/storeStageFacts';
import { tileTransfers } from '../core/tileTransfers';
import { resolveInstalledStoreRoute } from '../core/installedStoreRoute';
import { gameTaxonomyLabels } from '../core/gameTaxonomyLabels';
import { useSteamLocale } from '../core/useSteamLocale';
import { withReleaseContext, plainProblem, releaseListError, emptyReleaseList, NOT_OFFERED, servedReleases } from '../core/releaseListContext';
import { localStatus } from '../core/storeStandalone';
import { requestedStoreEntry, openFullscreenStore, exitFullscreenStore } from '../core/storeNavigation';
import { InstallAsk } from '../core/installAsk';
import { consumeDiscoveryIntent, consumeDiscoverySuggestion, DISCOVERY_ENTRY_EVENT } from '../core/storeDiscoveryEntry';
import { StoreAction } from '../core/storeAction';
import { useLocalStore } from '../core/localStoreLanding';
import { storeGameActivity } from '../core/storeGameActivity';
/** GameSourceHub Discovery API, kept separate from the local catalogue.
 * Remote data is for browsing ONLY. GameDeck's own catalogue remains the authority
 * for install/update, and the image pool avoids downloading offscreen artwork.
 */
import { oneRowPerGame, sameNamed, tileSteamNumber, tileTitle, yearsApart } from '../core/storeSourceFacts';
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { takeVerifiedSteamFocus } from '../core/steamFocus';
import { useInstallPhase } from '../core/installBusyLabel';
import { ButtonItem, Focusable, PanelSection, PanelSectionRow, TextField } from '@decky/ui';
import { ControllerGrid } from '../controllerGrid';
import { linearRowButton } from '../controllerLinearNav';
import { filesGone } from '../core/filesGone'; import { clearGone } from '../core/forgetGone'; import { catalogSheetActs, playThere, playTile, refreshFacts } from '../core/catalogSheetActs'; import { Tile, tileVerb, type Card } from '../core/storeTile';
import { showsAdult, withoutAdult } from '../core/storeGridInstallState';
import { useTileActions } from '../core/tileActions'; import { openTileMenu } from '../core/tileMenu';
import { recordDiscoveryDiagnostic } from '../core/frontendTelemetry';
import { ownedInSteamLibrary as steamOwns, steamComing } from '../core/steamOwnership';
import { openSteamStorePage } from '../core/steamShotViewer';
import { StoreGamePresentation } from '../core/storeGamePresentation';
import { catalogSheetVerbs } from '../core/catalogSheetVerbs';
import { hereLead, steamInstalled, useCatalogHere } from '../core/catalogHere';
import { useShortcutsHere, useSteamLive } from '../core/storeTilesLive';
import { ARRIVAL, lowerAtReturn, lowerNext, lowerShelves, upperShelves } from '../core/shelvesLater';
import { steamStoreMenuStatus, requestSteamMenuProbe } from '../steamStoreMenuExperimental';
import { autoEnrichStoreItem, needsStoreFacts } from '../core/storeMetadataOnDemand';
import { mergeDiscoveryMetadata, metadataAliasForCard } from '../core/storeDiscoveryMetadata';
import { tr, said, count, counted } from '../core/i18n';
import { rememberStoreViewport, restoreStoreViewport } from '../core/storeViewport';
import { firstControl, useFocusHandoff } from '../core/focusHandoff';
import { focusedIn } from '../core/focusReturn';
import { gridItemElement } from '../controllerGrid';
import { discoveryCards, discoveryFacets, discoveryShelves, sourcesOnly } from '../core/discoveryResponse';
import { moodsShown, storeTitle } from '../core/storeTitles';
import { catalogGameState, versionUnknown } from '../core/catalogGameState';

type Shelf = { title: string; items: Card[] };
// Outcome of the read-only MainMenu CEF probe, run on demand only.
const mainMenuTargetText = (target: string) => ({
  checking: tr('interrogation en cours (5 s max.)','querying (5 s max.)'), found: tr('trouvée','found'), no_labels: tr('trouvée, libellés absents','found, labels missing'),
  timeout: tr('pas de réponse en 5 s','no answer within 5 s'), unavailable: tr('inaccessible depuis les plugins','unreachable from the plugins'), not_checked: tr('non testée','not tested'),
} as Record<string, string>)[target] || tr('non testée','not tested');
const menuStateExplanation = (reason: string) => ({
  entry_rendered: tr('affichée sous Bibliothèque dans le menu Steam','shown under Library in the Steam menu'),
  entry_ready: tr('prête : elle apparaît à la prochaine ouverture du menu Steam','ready: it appears the next time the Steam menu opens'),
  waiting_for_main_menu: tr('menu Steam pas encore créé par Steam','Steam menu not created by Steam yet'),
  menu_component_unrecognized: tr('menu Steam trouvé mais structure inconnue (mise à jour Steam ?) : rien n’est modifié','Steam menu found but its structure is unknown (Steam update?): nothing is changed'),
  library_item_not_found: tr('« Bibliothèque » absente du menu Steam : rien n’est modifié','“Library” missing from the Steam menu: nothing is changed'),
  library_item_shape_changed: tr('structure du menu Steam inconnue : rien n’est modifié','unknown Steam menu structure: nothing is changed'),
  menu_render_unrecognized: tr('structure du menu Steam inconnue : rien n’est modifié','unknown Steam menu structure: nothing is changed'),
  entry_render_failed: tr('erreur interne, entrée retirée (voir le diagnostic)','internal error, entry removed (see the diagnostic)'),
  scan_failed: tr('erreur interne pendant la recherche du menu (voir le diagnostic)','internal error while looking for the menu (see the diagnostic)'),
  menu_wrapper_chain_too_long: tr('menu Steam entouré trop de fois par des plugins : rien n’y est ajouté, redémarrer Steam le remet à neuf','Steam menu wrapped too many times by plugins: nothing is added to it, restarting Steam resets it'),
  disabled: tr('désactivée','turned off'),
}[reason] || tr('état inconnu','unknown state'));
const SORT_LABELS: Record<string,string> = {recent:tr('Nouveautés','New releases'),popular:tr('Popularité','Popularity'),rating:tr('Notes','Ratings'),title:tr('Titre','Title'),random:tr('Au hasard','Random')};
const SIZE = 36;
/** The least time between an entry from the merged store and the install question it asked for (the A that asked is over). */
export const INTENT_PAUSE_MS = 600;
/** An A pressed on « Installer » while the sheet still links its game (« Association au catalogue… ») is kept this long. */
export const WISH_MS = 4000;
let lastShelfLimits: Record<string,number> = {};

/** A part of the page in the Quick Access panel: Decky's own section. In the full-screen Catalogue: the shelves and parts of core/storeShelf. */
function PanelShelf({ s, limit, onMore, renderTile, index }: { s: Shelf; index: number; limit: number; onMore: () => void; renderTile: (g: Card, slot: number, root: () => HTMLDivElement | null, shelf: string) => JSX.Element }) {
  const grid = useRef<HTMLDivElement>(null), more = s.items.length > limit;
  const shown: (Card | null)[] = more ? [...s.items.slice(0, Math.max(1, limit - 1)), null] : s.items.slice(0, limit);
  return <PanelSection title={s.title}><div data-gd-discovery-shelf={index}><ControllerGrid gridRef={grid} items={shown} minItemWidth={135} maxColumns={6} gap={14} fallbackColumns={2}
    renderItem={(game, slot) => game ? renderTile(game, slot, () => grid.current, `home:${index}`)
      : <StoreAction key="more" data-gd-store-shelf-more onOKActionDescription={tr('Tout afficher','Show all')} onClick={onMore} style={{ width: '100%', height: '100%', minHeight: 120 }}>{tr('Tout afficher','Show all')}</StoreAction>} /></div></PanelSection>;
}

/** What a collection's chip says under its title — its state only, stacked; never the service that made the list. */
export function collectionNote(item: { heuristic?: boolean; stale?: boolean; available?: boolean }): string {
  return [item.heuristic ? tr('Sélection automatique', 'Automatic selection') : '', item.stale ? tr('Pas à jour', 'Not up to date') : '',
    item.available === false ? tr('Indisponible', 'Unavailable') : ''].filter(Boolean).join(' · ');
}

/** The moods, the categories and the other ways in: one width, one gap (four a row). */
const PART_GRID = { minItemWidth: 210, maxColumns: 4, gap: 16, fallbackColumns: 4 };

export function GameSourceDiscoveryScreen(ctx: any) {
  const language=useSteamLocale() || 'en';
  const genreLabel=(value:string)=>gameTaxonomyLabels([value],'genres',language)[0];
  const { Navigation, ControllerScreen, fullscreen, goBack, header, passiveRpc, actionRpc, setMsg, setView, library, setSelectedGame, refresh, refreshCatalogCache, syncCatalogShortcut, settings, persistSetting } = ctx;
  const entrySerial = useRef(requestedStoreEntry().serial);
  const [selectionLocal,setSelectionLocal]=useState(false);
  const [diagnosticsOpen,setDiagnosticsOpen]=useState(false);
  const [standalone,setStandalone]=useState(false);
  const [silent,setSilent]=useState(false);
  const [steamOptionsOpen, setSteamOptionsOpen] = useState(false);  // Administration: one press away, not in the way of the shelves.
  // the home answered before, shown at once (core/discoveryHomeKept); what it depends on is its key
  const homeKey = showsAdult(settings) ? 'all' : 'filtered', [held] = useState(() => keptHome(homeKey));
  const [mode, setMode] = useState(discoveryNav.last.mode);
  const [collection, setCollection] = useState(discoveryNav.last.collection);
  const [collections, setCollections] = useKept<any[]>(held?.collections || []);
  const [storeContract, setStoreContract] = useState(!!held?.storeContract);
  const [catalogFreeInstall, setCatalogFreeInstall] = useState(!!held?.catalogFreeInstall);
  const [filtersOpen, setFiltersOpen] = useState(discoveryNav.last.filtersOpen);
  const [genreCounts, setGenreCounts] = useKept<Record<string, number>>(held?.genreCounts || {});
  const [expandedShelves, setExpandedShelves] = useState<Record<string,number>>(lastShelfLimits);
  const [search, setSearch] = useState(discoveryNav.last.search);
  const [genre, setGenre] = useState(discoveryNav.last.genre);
  const [source, setSource] = useState(discoveryNav.last.source);
  const [platform, setPlatform] = useState(discoveryNav.last.platform);
  const [sort, setSort] = useState(discoveryNav.last.sort);
  const [page, setPage] = useState(discoveryNav.last.page);
  const [genres, setGenres] = useKept<string[]>(held?.genres || []);
  const [sources, setSources] = useKept<string[]>(held?.sources || []);
  const [platforms, setPlatforms] = useKept<string[]>(held?.platforms || []);
  const [home, setHome] = useKept<Shelf[]>(held?.home || []);
  const [homeLoading, setHomeLoading] = useState(!held);
  const [homeStatus, setHomeStatus] = useState('');
  const [found, setRows] = useState<Card[]>([]);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [online, setOnline] = useState<boolean | null>(held ? true : null);
  const [reconnectToken, setReconnectToken] = useState(0);
  const [reconnecting, setReconnecting] = useState(false);
  const [browseRetry, setBrowseRetry] = useState(0);
  const [offlineCache, setOfflineCache] = useState(false);
  const [error, setProblem] = useState(''), [again, setAgain] = useState(false);
  /** What went wrong, in the player's words; `retry`: the install itself failed, the sheet's first action says « Réessayer ». */
  const setError = (text: string, retry = false) => { setProblem(plainProblem(text)); setAgain(!!text && retry); };
  const [similar, setSimilar] = useState('');
  const [selected, setSelected] = useState<Card | null>(null);
  const [details, setDetails] = useState<any>(null);
  const [remoteFacts, setRemoteFacts] = useState<any>(null);
  const [installBusy, setInstallBusy] = useState(false);
  const attemptedAutoMetadata = useRef(new Set<string>());
  const [shortcutStatus, setShortcutStatus] = useState(steamStoreMenuStatus);
  const seq = useRef(0);
  const selectionSeq = useRef(0);
  const selectedRef = useRef<Card | null>(null);
  const lastPressed = useRef({ id: '', at: 0 });
  const pageRef = useRef<HTMLDivElement>(null);
  // the page's measures (core/storePage): how many games a page of results holds, where a tile stands under the scene
  const places = useStorePages(), size = fullscreen ? places.list.size : SIZE, margins = useMemo(() => shelfMargins(places), [places]);
  const pages = Math.max(1, Math.ceil(total / size));
  const french = String(language).startsWith('fr');
  // a screen of another size holds more or fewer games a page: the first one stays on the page shown
  const sized = useRef(size);
  useEffect(() => { const was = sized.current; sized.current = size; if (was !== size) setPage(p => Math.floor((p * was) / size)); }, [size]);
  // Online: the shelves of the service worth a row. Without it: the local catalogue's games, on the same page
  const local = useLocalStore(ctx, online === false && !!fullscreen);
  const shelves = useMemo<Shelf[]>(() => !fullscreen ? home : online === false ? fullShelves([{ title: tr('Installés','Installed'), items: local.installed }, { title: tr('Dans le catalogue de cette console','In this console’s catalog'), items: local.rows }])
    : fullShelves(home), [home, online, fullscreen, local.installed, local.rows]);
  const stage = useState(createStageFocus)[0];
  const transferOf = tileTransfers(ctx.torrentJobs, ctx.downloads);
  // the tiles, the carousel and the sheet read the same Steam game, name and genres (steamNumber), and « Installé » for a game
  // the console has through a shortcut of the library
  const hereIds = useShortcutsHere([...shelves.flatMap(s=>s.items), ...found], (ctx as any).hereReaders);
  const viewportKey = JSON.stringify([mode, collection, search, genre, source, platform, sort, page, similar]);
  // asked for the tiles on screen or close to it, and the carousel's games: not for the 200 others of the shelves
  const alike = useMemo(() => sameNamed(found), [found]);   // the rows of one name at once: one game is shown once
  const live = useSteamLive(viewportKey, passiveRpc, language, selected ? [selected, details] : mode === 'home' ? [] : alike, mode === 'home' ? 400 : 1500);
  const rows = useMemo(() => oneRowPerGame(found), [found, live.told]);
  const years = useMemo(() => yearsApart(rows), [rows, live.told]);   // « Resident Evil 2 (2019) » beside another of that name
  const restoredKey = useRef('');
  // Controls that disappear under the controller focus hand it to the new content.
  const rootRef = useRef<HTMLSpanElement>(null);
  /** The page's first action (« Installer », « Jouer », « Dans votre bibliothèque Steam ») is one button whose words follow
   * the catalogue entry when it is linked: the focus lands on it when the page opens, whatever the time the link takes, and
   * the first A of the first 500 ms is the one that opened the game, and does nothing; a second one is the player's. */
  const detailInstallRef = useRef<HTMLDivElement>(null), installArrivedAt = useRef(0);
  const handoff = useFocusHandoff();
  /** the sheet's main verb (« Installer », « Jouer »), else its first control */ const mainVerb = () => detailInstallRef.current?.querySelector<HTMLElement>('[data-gd-sheet-main]') || firstControl(detailInstallRef.current);
  // Back from a game (B): its tile takes the focus in the very commit that draws the page again — before Steam gives it for a
  // moment to the rail (Découvrir's way) — and the handoff tries again after, when the tile was not yet there
  const backNow = useRef<(() => HTMLElement | null) | null>(null);
  const handoffNow = (resolve: () => HTMLElement | null) => { backNow.current = resolve; handoff(resolve); };
  useLayoutEffect(() => {
    const resolve = backNow.current; backNow.current = null;
    if (!resolve || selectedRef.current) return;
    try { const el = resolve(); if (el) takeVerifiedSteamFocus(el); } catch { /* the handoff tries again */ }
  });
  const openedFrom = useRef<{ shelf: string; slot: number; id: string } | null>(null);
  // the lower shelves after a return to the Selection: none at first, then a few per frame (core/shelvesLater)
  // (and at the arrival on the rubric: the page's first frame has what is on screen)
  const [homeLater, setHomeLater] = useState<number>(held ? ARRIVAL : -1);
  useEffect(() => {
    if (homeLater === -1) return;
    let frame = 0, timer: ReturnType<typeof setTimeout> | undefined;
    const now = () => setHomeLater((n) => lowerNext(n, Math.max(0, shelves.length - 2)));
    try { frame = requestAnimationFrame(() => { timer = setTimeout(now, 0); }); } catch { timer = setTimeout(now, 16); }
    return () => { try { cancelAnimationFrame(frame); } catch { /* none */ } if (timer) clearTimeout(timer); };
  }, [homeLater]);
  /** A game opened by the merged store's « Installer avec le Catalogue » (nova.stores revision 4): its install question opens
   * by itself once the sheet knows the game (`install`, at least INTENT_PAUSE_MS after the entry, so that the A that asked
   * never lands in it), and B in it, or an install started, goes back to the merged store (`nova`). */
  const intent = useRef<{ id: string; install: boolean; nova: boolean; at: number } | null>(null);
  /** … and until then no second sheet of the game is drawn over the one of Découvrir the player has just left (InstallAsk): its id. */
  const [asking, setAsking] = useState('');
  /** An A on the sheet's first action before it knew its game (measured: 150 ms after the tile's A, the entry still linking):
   * the player's own press, done once the game is known — never for another game, never later than WISH_MS. */
  const wish = useRef<{ id: string; at: number } | null>(null);
  const anchor = (name: string) => firstControl(rootRef.current?.parentElement?.querySelector(`[data-gd-discovery-anchor="${name}"]`));
  const toBrowse = () => handoff(() => anchor('browse'));
  const handoffEmptyGrid = () => {
    const grid = pageRef.current;
    if (grid && grid.contains(focusedIn(grid.ownerDocument)))
      handoff(() => anchor('browse-retry') || anchor('browse'));
  };
  useEffect(() => { const f = () => setShortcutStatus(steamStoreMenuStatus()); window.addEventListener('gamedeck-steam-menu-state', f); return () => window.removeEventListener('gamedeck-steam-menu-state', f); }, []);
  const call = async (kind: string, params: Record<string, any> = {}) => {
    const started = Date.now();
    try {
      const result = sourcesOnly(withoutAdult(await passiveRpc('get_gsh_discovery', [kind, params], 15000), showsAdult(settings)), kind);   // « Au hasard » too; the Catalogue's sources only
      recordDiscoveryDiagnostic(kind, result, Date.now() - started);
      return result;
    } catch (e) {
      // Never log the exception: RPC errors can embed private URL paths or tokens.
      recordDiscoveryDiagnostic(kind, {ok:false, failure_reason:'other'}, Date.now() - started);
      throw e;
    }
  };
  /** « Rechercher », from any tile or from a page of the online catalogue: « Tous les jeux », its field under the focus — one page of
   * results, whatever the door. */
  const toSearch = () => { requestStoreContentFocus('catalog-alternative', '[data-gd-store-search] input'); setView('catalog-alternative'); };
  const toLocal = () => setView('catalog-alternative');
  const retryConnection = () => {
    if (reconnecting) return;
    // Only once online (home drawn). While still offline the retry button stays
    // mounted and keeps the focus; an earlier version moved it to « Ouvrir le catalogue local » at once.
    handoff(() => anchor('home') || anchor('home-popular'));
    // Keep the retry button mounted while the RPC is pending. Unmounting it
    // drops the native Steam controller focus to <body>.
    setReconnecting(true); setError(''); setReconnectToken(value => value + 1);
  };
  const retryBrowse = () => {
    // Retry can succeed with no games: keep a persistent controller target.
    handoff(() => gridItemElement(pageRef.current, 0) || anchor('browse-retry') || anchor('browse'));
    setError(''); setBrowseRetry(value => value + 1);
  };
  // B from a page of the online catalogue: back on the control that opened it (a mood, a category)
  const backTo = useRef<(() => HTMLElement | null) | null>(null), similarTo = useRef('');
  const remember = (event: any) => { const way = String(event?.currentTarget?.getAttribute?.('data-gd-way') || ''); backTo.current = () => rootRef.current?.parentElement?.querySelector<HTMLElement>(`[data-gd-way="${way.replace(/["\\\\]/g, '')}"]`) || null; };
  const chooseGenre = (name: string) => { toBrowse(); setCollection(''); setGenre(name); setSearch(''); setSource('all'); setPlatform('all'); setSimilar(''); setPage(0); setMode('browse'); };
  const refreshHome = async () => {
    if (homeLoading) return;
    setHomeLoading(true);
    try {
      // Link-health revisions are advertised by capabilities, independently of
      // catalogue/ranking revisions. Only explicit refresh performs this probe.
      if (storeContract) {
        await call('capabilities', {refresh:true}).catch(() => null);
        await call('revision', {refresh:true}).catch(() => null);
      }
      const [result, selectionList] = await Promise.all([call('home', {refresh:true}), storeContract ? call('collections',{refresh:true}).catch(() => null) : Promise.resolve(null)]);
      if (selectionList?.ok && Array.isArray(selectionList.items)) { setCollections(selectionList.items); keepHome(homeKey, { collections: selectionList.items }); }
      if (result?.ok) { const shelves = discoveryShelves(result.sections); setHome(shelves); keepHome(homeKey, { home: shelves }, !result.offline); setHomeStatus(tr('Accueil à jour','Home up to date')); }
      else setHomeStatus(tr('Actualisation indisponible : l’accueil déjà chargé reste visible','Refresh unavailable: the home already loaded stays visible'));
    } catch { setHomeStatus(tr('Le catalogue en ligne ne répond pas : l’accueil reste celui d’avant.','The online catalog is not answering: the home stays as it was.')); }
    finally { setHomeLoading(false); }
  };
  const toggleSteamShortcut = async () => {
    if (!persistSetting) return;
    const enabled = !settings?.experimental_steam_store_menu;
    await persistSetting({ experimental_steam_store_menu: enabled }, enabled ? tr('Catalogue ajouté au menu Steam (sous Bibliothèque)','Catalog added to the Steam menu (under Library)') : tr('Catalogue retiré du menu Steam','Catalog removed from the Steam menu'));
  };

  const chooseFilter=(value:string,update:(value:string)=>void)=>{setCollection('');setPage(0);update(value);};

  useEffect(() => {
    const entered = discoveryNav.entered; discoveryNav.entered = false;
    if (reconnectToken === 0 && !entered && held && keptHomeFresh(homeKey)) return;   // answered less than ten minutes ago: nothing is asked
    let disposed = false; setHomeLoading(!held);
    void (async () => {
      const capabilities = await call('capabilities', { refresh: reconnectToken > 0 }).catch(() => null);
      if (disposed) return;
      if (!capabilities?.ok) {
        // A home of before is on screen: it stays, said to be the last visit's
        if (held && capabilities?.failure_reason !== 'unconfigured') { setOfflineCache(true); setReconnecting(false); setHomeLoading(false); return; }
        // Never navigate on a network failure: the controller must retain its
        // selected Store tab and the independent Steam-menu diagnostic controls.
        if (held) { forgetHome(); setHome([]); }   // no service any more: nothing of it is kept
        setOnline(false); setStandalone(capabilities?.failure_reason==='unconfigured'); setSilent(capabilities==null); setReconnecting(false); setHomeLoading(false);
        setError(String(capabilities?.error || tr('Le catalogue en ligne ne répond pas.','The online catalog is not answering.')).slice(0, 480));
        return;
      }
      setError('');
      setOnline(true); setStandalone(false); setSilent(false); setReconnecting(false);
      setStoreContract(capabilities.storeContractVersion === 1);
      setCatalogFreeInstall(capabilities.supportsCatalogFreeInstall === true);
      keepHome(homeKey, { storeContract: capabilities.storeContractVersion === 1, catalogFreeInstall: capabilities.supportsCatalogFreeInstall === true });
      if (capabilities.storeContractVersion === 1) void call('collections').then(result => {
        if (!disposed && result?.ok && Array.isArray(result.items)) { setCollections(result.items); keepHome(homeKey, { collections: result.items }); }
      }).catch(() => null);
      // Each part is shown when it arrives. The four answers used to be awaited together: the genres, there after
      // 0.7 s, waited for the selections, 3.4 s on a console.
      const shown = (request: Promise<any>, show: (reply: any) => void) => request.then(reply => { if (!disposed && reply?.ok) { show(reply); return true; } return false; }, () => false);
      let current = false;
      const answers = await Promise.all([
        shown(call('home'), h => { const shelves = discoveryShelves(h.sections); if (!held) setHomeLater(ARRIVAL); setHome(shelves); setOfflineCache(!!h.offline); current = !h.offline && !h.kept && !h.sizes_pending; keepHome(homeKey, { home: shelves }); }),
        shown(call('facets', { kind: 'genre' }), g => { const names = discoveryFacets(g.values), counts = g.counts && typeof g.counts === 'object' ? g.counts : {}; setGenres(names); setGenreCounts(counts); keepHome(homeKey, { genres: names, genreCounts: counts }); }),
        shown(call('facets', { kind: 'source' }), s => { const names = discoveryFacets(s.values); setSources(names); keepHome(homeKey, { sources: names }); }),
        shown(call('facets', { kind: 'platform' }), p => { const names = discoveryFacets(p.values); setPlatforms(names); keepHome(homeKey, { platforms: names }); }),
      ]);
      if (disposed) return;
      if (current && answers.every(Boolean)) keepHome(homeKey, {}, true);
      setHomeLoading(false);
    })();
    return () => { disposed = true; };
  }, [reconnectToken]);

  useEffect(() => {
    if (mode !== 'browse' || online !== true) return;
    const token = ++seq.current;
    setBusy(true);
    const timer = setTimeout(() => {
      void (async () => {
        try {
          const result = await call(collection ? 'collection' : 'games', { collection, search, genre, source, platform, sort, page, limit: size, similar_to: similar });
          if (token !== seq.current) return;
          if (!result?.ok) {
            handoffEmptyGrid(); setRows([]); setTotal(0); setHasMore(false);
            setError(String(result?.error || tr('Les jeux ne se chargent pas.','The games do not load.')).slice(0, 480));
            return;
          }
          const nextRows = discoveryCards(result.items);
          if (!nextRows.length) handoffEmptyGrid();
          setRows(nextRows);
          setTotal(Math.max(0, Number(result.total || 0)));
          setHasMore(!!result.has_more);
          setOfflineCache(!!result.offline);
          setError('');
        } catch (_e) {
          if (token === seq.current) {
            handoffEmptyGrid(); setRows([]); setTotal(0); setHasMore(false);
            setError(tr('Le catalogue en ligne ne répond pas.','The online catalog is not answering.'));
          }
        } finally { if (token === seq.current) setBusy(false); }
      })();
    }, search ? 350 : 0);
    return () => { clearTimeout(timer); ++seq.current; };
  }, [online, mode, collection, search, genre, source, platform, sort, page, similar, browseRetry, size]);
  useEffect(() => { discoveryNav.last = { collection, search, genre, source, platform, sort, page, mode, filtersOpen }; }, [collection, search, genre, source, platform, sort, page, mode, filtersOpen]);
  useEffect(() => { lastShelfLimits = { ...expandedShelves }; }, [expandedShelves]);
  // Focus state is already keyed by title/slot; retain its physical scroll position
  // as well, including after opening a game detail or remounting a Store route.
  useEffect(() => {
    if (selected || restoredKey.current === viewportKey || !(mode === 'home' ? shelves.length : rows.length)) return;
    restoredKey.current = viewportKey;
    const id = setTimeout(() => restoreStoreViewport('discovery', `${viewportKey}:browse`, pageRef.current), 35);
    return () => clearTimeout(id);
  }, [selected, viewportKey, shelves, rows]);

  // Back from a game started on its page (core/playReturn): that page opens again, once
  useEffect(() => { const card = ctx.storeMode ? (ctx as any).playReturn?.take?.('catalog-discovery') : null; if (card) void open(card); }, []);
  const open = async (card: Card, localEntry = false) => {
    const now = Date.now();
    if (intent.current && intent.current.id !== card.id) intent.current = null;
    if (lastPressed.current.id === card.id && now - lastPressed.current.at < 500) return;
    lastPressed.current = { id: card.id, at: now };
    wish.current = null;
    setAsking(intent.current?.install && intent.current.nova ? card.id : '');
    const token = ++selectionSeq.current;
    // The focused tile disappears: the focus goes to the page's first action at once. Until the entry is linked it reads
    // « Association au catalogue… » and A does nothing; its words then change in place, the focus stays on it.
    installArrivedAt.current = now;
    handoff(mainVerb);
    setSelectionLocal(localEntry);
    selectedRef.current = card; setSelected(card); setDetails(null); setRemoteFacts(null); setError('');
    const alias = metadataAliasForCard(card);
    // Display-only metadata: at most one small cached request per opened card,
    // never one per catalogue tile and never an installation source.
    if (!localEntry && alias && (needsStoreFacts(card) || !card.artwork?.hero || !card.screenshots?.length)) {
      void (storeContract ? call('detail', { id: card.id }).then(response => response?.ok && response.item?.id === card.id
        ? {ok:true, items:[{requested_id:alias, presentation:response.item}]}
        : call('metadata', {ids:[alias]})) : call('metadata', { ids: [alias] })).then((response: any) => {
        if (token === selectionSeq.current && selectedRef.current?.id === card.id) setRemoteFacts(response);
      }).catch(() => null);
    }
    // The remote canonical ID is NEVER passed to install_catalog.
    const localGame = await (localEntry ? actionRpc('get_catalog_entry',[card.id],tr('Fiche du jeu','Game details'),15000) : passiveRpc('resolve_gsh_discovery_entry', [card.id, card.store_appid, card.title], 15000)).catch(() => null);
    if (token === selectionSeq.current && selectedRef.current?.id === card.id) setDetails(localGame?.id ? localGame : false);
  };
  useEffect(() => {
    if (!fullscreen) return;
    // A game opened from outside the Catalogue (NovaHome's Découvrir, Steam's Downloads, a game's page): its sheet's B goes
    // back there at once (sheetBack), not to the Catalogue's home first
    const receive=()=>{if(entrySerial.current!==requestedStoreEntry().serial)return;const card=consumeDiscoverySuggestion(),asked=consumeDiscoveryIntent();if(card){
      intent.current=asked.intent==='install'||asked.returnTo==='nova'?{id:card.id,install:asked.intent==='install',nova:asked.returnTo==='nova',at:Date.now()}:null;
      openedFrom.current={shelf:'outside',slot:-1,id:card.id};void open(card);}};
    window.addEventListener(DISCOVERY_ENTRY_EVENT,receive);receive();
    return()=>window.removeEventListener(DISCOVERY_ENTRY_EVENT,receive);
  },[fullscreen]);
  useEffect(() => {
    const chosen = selectedRef.current;
    const id = String(details?.id || '');
    if (!chosen || !id || !needsStoreFacts(details) || attemptedAutoMetadata.current.has(id)) return;
    attemptedAutoMetadata.current.add(id);
    let live = true;
    void (async () => {
      const result = await autoEnrichStoreItem(passiveRpc, id).catch(() => null);
      if (!live || !result?.ok || result?.already || selectedRef.current?.id !== chosen.id) return;
      const newer = await passiveRpc('get_catalog_entry', [id], 20000).catch(() => null);
      if (live && newer?.id === id && selectedRef.current?.id === chosen.id) setDetails(newer);
    })();
    return () => { live = false; };
  }, [selected?.id, details?.id]);
  const close = () => {
    under.current = [];
    // Back on the grid: same scroll position (restore effect re-armed) and the opened tile.
    const from = openedFrom.current;
    // Back to a tile of the two first shelves, the hero or the local shelf: the shelves further down are drawn after the first
    // frame (homeLater), not in the task that draws the page again and gives the focus back (58 to 83 ms with all of them)
    setHomeLater(lowerAtReturn(from, mode));
    restoredKey.current = '';
    handoffNow(() => {
      if (!from) return anchor(mode === 'browse' ? 'browse' : 'home-entry') || anchor('home-popular') || null;
      const grid = from.shelf === 'browse' ? pageRef.current
        : rootRef.current?.parentElement?.querySelector(`[data-gd-discovery-shelf="${from.shelf.slice(5)}"] [data-gd-grid]`) || null;
      const cards = from.shelf === 'browse' ? rows : (shelves[Number(from.shelf.slice(5))]?.items || []);
      return cards[from.slot]?.id === from.id ? gridItemElement(grid, from.slot) : (anchor(mode === 'browse' ? 'browse' : 'home-entry') || null);
    });
    intent.current = null; wish.current = null; ++selectionSeq.current; selectedRef.current = null; setSelected(null); setDetails(null); setRemoteFacts(null); setError('');
  };
  const leave = () => {
    openedFrom.current = null; intent.current = null; wish.current = null; ++selectionSeq.current; selectedRef.current = null; setSelected(null); setDetails(null); setRemoteFacts(null); setError('');
    exitFullscreenStore();
  };
  /** The sheets under this one (another version, a game of the same name): B goes back to the last. */
  const under = useRef<{ card: Card; local: boolean }[]>([]);
  const openOver = (row: Card) => { if (selectedRef.current) under.current.push({ card: selectedRef.current, local: selectionLocal }); void open(row, true); };
  const sheetBack = () => { const was = under.current.pop(); if (was) void open(was.card, was.local); else if (openedFrom.current?.shelf === 'outside') leave(); else close(); };
  const openInstalled = async (entry: any = details) => {
    const id = String(entry?.installed_game_id || ''),token=selectionSeq.current,selection=selectedRef.current?.id;
    const row = (library || []).find((g: any) => String(g?.id) === id) || (id ? await actionRpc('get_game', [id], tr('Jeu local','Local game'), 10000) : null);
    if (row?.id) { if(ctx.storeMode){
      if(selectionSeq.current!==token||selectedRef.current?.id!==selection)return;
      setInstallBusy(true);
      try{
        const destination=await resolveInstalledStoreRoute(row,entry,syncCatalogShortcut);
        if(selectionSeq.current!==token||selectedRef.current?.id!==selection)return;
        if(destination.ok&&destination.route)Navigation.Navigate(destination.route);else setError(destination.error||tr('Page du jeu indisponible','Game page unavailable'));
      }finally{if(selectionSeq.current===token)setInstallBusy(false);}
      return;
    }setSelectedGame(row); setView('game:' + row.id); }
    else setError(tr('Installation locale introuvable','Local install not found'));
  };
  const sheetSeq = selectionSeq.current;
  const { play, setAside, forget, pickVersion } = catalogSheetActs({ entry: details?.id ? details : null, working: installBusy, setWorking: setInstallBusy, setError, ctx, still: () => sheetSeq === selectionSeq.current, show: (fresh) => { if (fresh) setDetails(fresh); },
    played: () => { if (selectedRef.current) (ctx as any).playReturn?.here?.(Number(details.steam_appid), 'catalog-discovery', selectedRef.current); }, repair: (entry) => openInstalled(entry) });
  const activity = storeGameActivity(details?.id || (selected as any)?.id, ctx.torrentJobs, ctx.downloads);
  const { busyLabel, setPhase } = useInstallPhase();
  const install = async () => {
    if (activity && activity.blocksInstall !== false && (!details?.installed || filesGone(details))) { focusTransferRow(activity.id); setView('downloads'); return; }
    let game = details;
    const chosen = selectedRef.current;
    const token = selectionSeq.current;
    if ((!game?.id && !(game === false && catalogFreeInstall)) || !chosen || installBusy) return;
    const nova = !!intent.current?.nova && intent.current.id === chosen.id;   // B or an install started: back to the merged store
    setInstallBusy(true); setError('');
    try {
      let preparedChoices: any = null, asked = false;
      if (!game?.id) {
        asked = true;
        const prepared = await actionRpc('prepare_gsh_discovery_install', [chosen.id, chosen.title], tr('Préparation du jeu','Preparing the game'), 45000);
        if (selectedRef.current?.id !== chosen.id || token !== selectionSeq.current) return;
        if (!prepared?.ok || !prepared.entry?.id) { setError(String(prepared?.error || tr('Préparation du jeu impossible pour le moment','The game cannot be prepared for now')), true); return; }
        game = prepared.entry; preparedChoices = prepared.choices; setDetails(game);
      }
      if (game.installed && !filesGone(game)) { await openInstalled(game); return; }
      let choices = preparedChoices || await actionRpc('get_catalog_release_choices', [game.id], tr('Versions publiées','Published versions'), 45000);
      if(releaseListError(choices)){setError(releaseListError(choices),choices?.code!==NOT_OFFERED);return;}
      let sources = choices?.ok && Array.isArray(choices.items) ? choices.items : (Array.isArray(game.sources) ? game.sources : []);
      if (!sources.length && !asked) {
        // The local entry lists nothing installable — the service this card comes from is asked for its own versions.
        const served = await servedReleases(chosen, actionRpc);
        if (selectedRef.current?.id !== chosen.id || token !== selectionSeq.current) return;
        if (served) { game = served.entry; choices = served.choices; sources = served.choices.items; setDetails(game); }
      }
      if (!sources.length) { setError(emptyReleaseList(choices,tr('Aucune version installable dans le catalogue local','No installable version in the local catalog'))); return; }
      const dialogs = await import('../steamLike');
      const choice = await dialogs.openInstallDialog(String(game.title || selected?.title || ''), sources, 0, Number(game.store_appid || 0), String(game.installed_version || ''), game);
      if (!choice) { const reason = dialogs.takeInstallDialogError(); if (reason) setError(reason, true); else if (nova && selectedRef.current?.id === chosen.id) leave(); return; }
      const picked = choice.source || sources[Math.max(0, Math.min(sources.length - 1, Number(choice.sourceIndex || 0)))];
      if (!picked || selectedRef.current?.id !== chosen.id || token !== selectionSeq.current) return;
      const opts: any = withReleaseContext({},picked,choice.downloadOnly);
      if (choice.variantId) opts.variant_id = String(choice.variantId);
      if (choice.installRoot && !choice.isDefault) opts.install_root = String(choice.installRoot);
      if (filesGone(game)) { const why = await clearGone(game.installed_game_id, actionRpc); if (why) { setError(why); return; } }
      setPhase('install');
      const result = await actionRpc('install_catalog', [game.id, String(picked.provider || ''), String(picked.id || ''), opts], tr('Installation','Installing'), 1800000);
      if (result?.queued) { setMsg(said.ok(tr('Téléchargement ajouté','Download added'))); const later = () => void Promise.resolve(refresh?.()).catch(() => {}); if (nova) { leave(); later(); return; } focusTransferRow(result.job_id); setView('downloads'); later(); return; }   // the page moves first, the lists are read after
      if (!result?.ok) { setError(String(result?.error || tr('Installation impossible','Install failed')), true); return; }
      setPhase('steam');
      const fresh = await actionRpc('get_catalog_entry', [game.id], tr('Catalogue','Catalog'), 15000);
      if (fresh?.id && syncCatalogShortcut && !opts.trial) await syncCatalogShortcut(fresh, true);
      if (refreshCatalogCache) await refreshCatalogCache();
      if (refresh) await refresh();
      setMsg(said.ok(tr('Installé','Installed')));
      const now = fresh?.id ? fresh : { ...game, installed: true, installed_game_id: result.game?.id };
      const still = selectedRef.current?.id === chosen.id && token === selectionSeq.current;
      if (still && !nova) {
        // The sheet stays, « Jouer » in the place of « Installer » and under the focus — a player reading further down keeps theirs
        const verbs = detailInstallRef.current, on = verbs && focusedIn(verbs.ownerDocument);
        setDetails(now); if (!on || verbs.contains(on)) handoff(mainVerb);
        return;
      }
      // Gone from the sheet meanwhile, or back to Découvrir's own sheet: the « installed » moment waits in the Catalogue
      try { window.dispatchEvent(new CustomEvent('gamedeck-installed', { detail: now })); } catch { /* no window in a bench */ }
      if (nova && still) leave();
    } finally { setInstallBusy(false); setPhase(''); }
  };
  // The merged store asked for the install question: opened once the sheet knows the game, never by the A that asked
  useEffect(() => {
    const want = intent.current;
    if (!want?.install || !selected || selected.id !== want.id || !(details?.id || (details === false && catalogFreeInstall))) return;
    const id = setTimeout(() => { if (want.install && intent.current === want && selectedRef.current?.id === want.id) { want.install = false; void install(); } },
      Math.max(0, want.at + INTENT_PAUSE_MS - Date.now()));
    return () => clearTimeout(id);
  }, [selected?.id, details, catalogFreeInstall]);
  // The A kept while the sheet linked its game: done once it is known, if « Installer » is still what that A pressed (not a
  // game found installed or owned on Steam, whose first action is another), and never twice with the merged store's question
  useEffect(() => {
    const w = wish.current;
    if (!w || details === null) return;
    wish.current = null;
    const chosen = selectedRef.current;
    if (!chosen || chosen.id !== w.id || Date.now() - w.at > WISH_MS || (intent.current?.install && intent.current.id === w.id)) return;
    if (details?.installed || steamOwns(tileSteamNumber(details?.store_appid ? details : chosen))) return;
    if (details?.id || (details === false && catalogFreeInstall)) void install();
  }, [details, catalogFreeInstall]);
  const similarGames = () => { if (!selected) return; similarTo.current = selected.title; backTo.current = null; setCollection(''); setSimilar(selected.id); setMode('browse'); setPage(0); close(); openedFrom.current = null; toBrowse(); };
  const isHere = (card: Card) => hereIds.has(card.id) || steamInstalled(tileSteamNumber(card));
  const stageGame = (card: Card, shelf: string): StageGame => ({ key: `${shelf}|${card.id}`, card, here: isHere(card), installing: transferOf(card)?.percent });
  const cardAt = (shelf: string, slot: number, id: string) => { const list = shelf === 'browse' ? rows : shelves[Number(shelf.slice(5))]?.items || []; return list[slot]?.id === id ? list[slot] : list.find((g) => g.id === id); };
  const openTile = (g: Card, slot: number, shelf: string, root: () => HTMLDivElement | null) => { under.current = []; openedFrom.current = { shelf, slot, id: g.id }; rememberStoreViewport('discovery', `${viewportKey}:${shelf}`, root(), g.id, slot); void open(g, online === false); };
  const playCard = (card: Card) => { const known = stageFactsKnown(card.id); return playTile(card, ctx, async () => (!known.old && known.entry?.installed ? known.entry : passiveRpc('resolve_gsh_discovery_entry', [card.id, card.store_appid, card.title], 15000)), () => open(card)); };
  const shelfTile = (n: number) => rootRef.current?.parentElement?.querySelector<HTMLElement>(`[data-gd-discovery-shelf="${n}"] [data-gd-store-tile]`) || null;
  const actions = useTileActions({
    open: openTile,
    menu: (g, slot, shelf, root, at) => { const place = actions(shelf, slot, root), verb = tileVerb(g, isHere(g), transferOf(g)?.percent);
      openTileMenu({ name: tileTitle(g, french), verb: verb.word, act: () => place.act(g), open: () => place.open(g),
        ...(shelf.startsWith('home:') ? { rows: shelves.filter((_, n) => shelfTile(n)).map((s) => s.title), here: Number(shelf.slice(5)), tileOf: shelfTile } : {}) }, at); },
    focused: (s, id, shelf, root) => { discoveryNav.focus = { id, slot: s, page, mode, shelf }; rememberStoreViewport('discovery', `${viewportKey}:${shelf}`, root(), id, s);
      const card = shelf === 'browse' ? undefined : cardAt(shelf, s, id); if (card) stage.dwell(stageGame(card, shelf)); },
    // X does what the scene's button says: plays, shows the transfer, or opens the sheet on its install question
    act: (g, slot, shelf, root) => {
      const transfer = transferOf(g), verb = tileVerb(g, isHere(g), transfer?.percent).id;
      if (verb === 'transfer') { focusTransferRow(transfer!.id); setView('downloads'); return; }
      if (verb === 'play') { void playCard(g); return; }
      if (verb === 'library') { Navigation?.Navigate?.(`/library/app/${tileSteamNumber(g)}`); return; }
      if (verb === 'store') { openSteamStorePage(tileSteamNumber(g), document.activeElement); return; }
      openTile(g, slot, shelf, root); wish.current = { id: g.id, at: Date.now() };
    },
  });
  // the scene opens on the first game, or on the one the player had left when its tile is on screen (never a game no shelf in sight shows)
  const firstShelf = shelves[0]?.items[0]?.id || '';
  useEffect(() => {
    if (!fullscreen || !firstShelf) return;
    const was = discoveryNav.focus.shelf.startsWith('home:') ? cardAt(discoveryNav.focus.shelf, discoveryNav.focus.slot, discoveryNav.focus.id) : undefined, now = stage.engaged();
    const left = was && rootRef.current?.parentElement?.querySelector(`[data-gd-discovery-shelf="${discoveryNav.focus.shelf.slice(5)}"] [data-gd-store-game-id="${was.id.replace(/["\\]/g, '')}"]`)?.getBoundingClientRect();
    if (was && left && left.top < places.shelf.limit && left.bottom > 0) stage.show(stageGame(was, discoveryNav.focus.shelf)); else if (!now || !shelves.some((s) => s.items.some((g) => g.id === now.card.id))) stage.show(stageGame(shelves[0].items[0], 'home:0'));
  }, [firstShelf, hereIds, live.told]);
  // an install that goes on, a game the console now has: the scene follows, the focus on the same tile
  useEffect(() => { const now = fullscreen ? stage.engaged() : null; if (now) stage.renew(stageGame(cardAt(now.key.split('|')[0], -1, now.card.id) || now.card, now.key.split('|')[0])); });
  const findNow = useRef(toSearch); findNow.current = toSearch;
  const find = useRef(() => findNow.current()).current;
  const tile = (card: Card, slot: number, root: () => HTMLDivElement | null = () => pageRef.current, shelf = 'browse') => {
    const acts = actions(shelf, slot, root), last = discoveryNav.focus;
    return <Tile language={language} here={isHere(card)} told={live.told} near={live.near} year={shelf === 'browse' ? years.get(card.id) : undefined} key={(shelf === 'browse' && fullscreen ? '' : card.id + ':') + slot} game={card} slot={slot} installing={transferOf(card)?.percent}
      act={fullscreen ? acts.act : undefined} find={fullscreen ? find : undefined} options={fullscreen ? acts.menu : undefined} margins={fullscreen && shelf !== 'browse' ? margins : undefined}
      preferred={mode === last.mode && (mode === 'home' ? card.id === last.id && shelf === last.shelf : (page === last.page ? card.id === last.id : slot === last.slot))} open={acts.open} focus={acts.focus} />;
  };

  // the console has the game already by another way (installed by Steam, a shortcut of the library): « Jouer », as Découvrir
  const here = useCatalogHere(selected ? { ...selected, ...(details?.id ? details : {}), store_appid: details?.store_appid || (selected as any)?.store_appid } : null, (ctx as any).hereReaders);
  // the number its tile and the scene read, so that X and the sheet's first cell are one
  const steamApp = selected ? tileSteamNumber({ ...selected, ...(details?.id ? { ...details, store_appid: details.store_appid || (selected as any).store_appid } : {}) }) : 0;
  const coming = !details?.installed && !here && steamComing(steamApp), steamOwned = coming || (!details?.installed && !here && steamOwns(steamApp));
  const playHere = () => { if (here) playThere(here.app, String(selected?.title || ''), ctx); };
  // ONE sheet of the Catalogue (catalogSheetVerbs): the same verbs and words as « Tous les jeux »; « Jeux similaires » last
  const linked: any = details?.id ? details : null, installedHere = !!linked?.installed;
  const [metadataBusy, setMetadataBusy] = useState(false);
  const refreshInfo = async () => {
    const id = String(linked?.id || ''), token = selectionSeq.current;
    if (!id || metadataBusy) return;
    setMetadataBusy(true);
    try {
      const why = await refreshFacts(id, ctx, () => token === selectionSeq.current, setDetails);
      if (why) setError(why);
    } finally { setMetadataBusy(false); }
  };
  // The A that opened the game never reaches its first action (measured on the console): any press is the player's own and
  // is done, even in the first half-second. Only the repeats of an A still held from the tile are not new presses.
  if (selected && asking === selected.id) {
    const unlinked = details === false && !catalogFreeInstall && online !== null;
    return <ControllerScreen sheet onBack={sheetBack} fullscreen={fullscreen}><InstallAsk key={selected.id} title={tileTitle(selected, french)} boxRef={detailInstallRef} busy={installBusy && !!busyLabel} back={sheetBack}
      problem={error || (unlinked ? tr('Ce jeu n’est pas encore dans le Catalogue de cette console. Synchronisez les sources, puis réessayez.','This game is not in this console’s Catalog yet. Sync the sources, then try again.') : '')}
      saying={busyLabel || tr('Recherche de la version à installer…','Looking for the version to install…')} retry={error && !unlinked ? () => void install() : undefined}
      sheet={() => { setAsking(''); handoff(mainVerb); }} /></ControllerScreen>;
  }
  if (selected) return <ControllerScreen sheet onBack={sheetBack} fullscreen={fullscreen}>
    <StoreGamePresentation key={selected.id} trailer={settings?.game_trailer === true} onClose={fullscreen ? sheetBack : undefined} discovery={!selectionLocal} game={mergeDiscoveryMetadata(selected, remoteFacts, metadataAliasForCard(selected))} enriched={details || (details === false ? null : undefined)} activity={activity}
      entries={{ call: passiveRpc, open: openOver }} refresh={linked ? { busy: metadataBusy, run: () => void refreshInfo() } : undefined} steamIsMain={steamOwned || here?.by === 'steam'}
      hereBy={here?.by} hereLine={here && !installedHere ? hereLead(here, tr(true, false)) : undefined}
      state={linked ? catalogGameState(linked) : undefined} verbsRef={detailInstallRef} verbs={catalogSheetVerbs({ installed: installedHere, gone: filesGone(linked), working: installBusy, busyLabel, again, activity, steamOwned, here: here?.by, coming,
        linking: details === null, unavailable: details === false && !catalogFreeInstall, similar: true, version_unknown: versionUnknown(linked),
        update_available: !!linked?.update_available, update_version: String(linked?.update_version || ''), update_declined: String(linked?.update_declined || '') },
        { play: () => void play(), openInstalled: () => void openInstalled(), setAside: () => void setAside(), pickVersion: () => void pickVersion(), forget: () => void forget(), similar: similarGames, back: sheetBack,
          transfer: () => { if (activity) { focusTransferRow(activity.id); setView('downloads'); } }, playHere, openHere: () => { if (here) Navigation?.Navigate?.(`/library/app/${here.app}`); },
          openSteam: () => { Navigation?.Navigate?.(`/library/app/${steamApp}`); },
          install: () => { if (details === null && selectedRef.current) { wish.current = { id: selectedRef.current.id, at: Date.now() }; return; } void install(); } })}
      notes={<>
        {details === false && !catalogFreeInstall && <p>{tr('Synchroniser les sources pour associer ce jeu à une entrée locale vérifiée avant l’installation.','Sync your sources to link this game to a checked local entry before installing.')}</p>}
        {error && <p role="alert">{error}</p>}
      </>} />
  </ControllerScreen>;

  const browseWay = (change: () => void) => { toBrowse(); setCollection(''); setSearch(''); setGenre('all'); setSource('all'); setPlatform('all'); setSimilar(''); setPage(0); change(); setMode('browse'); };
  const filterOf = (id: string, label: string, value: string, everything: string, list: string[], choose: (value: string) => void, name = (v: string) => v): StoreFilter =>
    ({ id, label, value, all: 'all', options: [{ data: 'all', label: everything }, ...list.filter((x) => x !== 'all').map((data) => ({ data, label: name(data) }))], choose: (v) => chooseFilter(v, choose) });
  const filters: StoreFilter[] = [filterOf('genre', 'Genre', genre, tr('Tous les genres','All genres'), genres, setGenre, genreLabel), filterOf('source', 'Source', source, tr('Toutes les sources','All sources'), sources, setSource),
    filterOf('platform', tr('Plateforme','Platform'), platform, tr('Toutes les plateformes','All platforms'), platforms, setPlatform)];
  const sorting: StoreFilter = { id: 'sort', label: tr('Trier','Sort'), value: sort, all: 'recent', options: ['recent','popular','rating','title','random'].map((data) => ({ data, label: SORT_LABELS[data] })), choose: (v) => chooseFilter(v, setSort) };
  const collectionTitle = collection ? storeTitle(collections.find((item) => item.id === collection)?.title || collection) : '';
  /** A mood, a category, « Nouveautés »…: the page of « Tous les jeux », on the online catalogue's games. B goes back to the shelves. */
  const browsePage = () => {
    // a mood or the games close to one are a filter like the others: said on the button, taken away by « Tout effacer »
    const fixed: StoreFilter[] = collection ? [{ id: 'collection', label: tr('Envie','Mood'), value: collection, all: '', options: [{ data: collection, label: collectionTitle }], choose: () => {} }]
      : similar ? [{ id: 'similar', label: tr('Jeux similaires','Similar games'), value: similar, all: '', options: [{ data: similar, label: similarTo.current || tr('Jeux similaires','Similar games') }], choose: () => {} }] : [];
    const tools: StoreListTools = { search, toSearch, filters: [...fixed, ...filters], clear: () => { setCollection(''); setSimilar(''); setGenre('all'); setSource('all'); setPlatform('all'); setPage(0); }, sort: collection ? undefined : sorting };
    const last = !hasMore && page + 1 >= pages, turn = (d: number) => setPage(p => Math.max(0, Math.min(last && d > 0 ? p : p + d, Math.max(pages - 1, hasMore ? p + 1 : 0))));
    return <ControllerScreen onBack={() => { handoff(() => backTo.current?.() || firstControl(rootRef.current?.parentElement?.querySelector('[data-gd-store-tile]'))); setMode('home'); }} fullscreen onTrigger={pages > 1 || hasMore ? turn : undefined} triggerHint={pages > 1 || hasMore ? 'Page' : undefined}>
      <span ref={rootRef} hidden />
      <StoreListPage><StoreListBar anchor="browse" tools={tools} said={error || (busy && !rows.length) ? '' : listSaid(page, pages, total)} />
        <StoreListGrid games={rows} gridRef={pageRef} renderTile={(g, i) => tile(g, i)} turn={turn} more={!last} first={!page} waiting={busy || online === null} stamp={rows}
          empty={error || online === false ? <span data-gd-discovery-anchor="browse-retry"><StoreEmpty title={tr('Les magasins ne répondent pas','The stores are not answering')} hint={tr('Ils reviendront avec le réseau. Le catalogue de cette console reste là.','They will come back with the network. This console’s own catalog is still here.')}>
              <StoreAction className="gd-primary-install" onClick={online === false ? retryConnection : retryBrowse}>{tr('Réessayer','Try again')}</StoreAction><StoreAction onClick={toLocal}>{tr('Tous les jeux','All games')}</StoreAction></StoreEmpty></span>
            : <StoreEmpty title={tr('Aucun jeu pour ces filtres','No game for these filters')} hint={tr('Essayer un autre genre, ou tout effacer.','Try another genre, or clear them all.')}><StoreAction onClick={tools.clear}>{tr('Tout effacer','Clear all')}</StoreAction></StoreEmpty>} />
      </StoreListPage></ControllerScreen>;
  };
  /** The Selection: the scene of the game in focus, then the shelves — the first one whole as the page opens — and, after them, the ways in. */
  const homePage = () => {
    const moods = moodsShown(collections, shelves.map((shelf) => shelf.title));
    const later = homeLater !== ARRIVAL && online === true, drawn = [...upperShelves(shelves, homeLater), ...lowerShelves(shelves, homeLater)], status = localStatus(online, standalone, silent);
    const awaited = !shelves.length && (online === null || (online === true && homeLoading) || (online === false && local.loading));
    const retry = !standalone && <StoreAction aria-disabled={reconnecting || undefined} onClick={retryConnection}>{reconnecting ? tr('Connexion…','Connecting…') : tr('Réessayer','Try again')}</StoreAction>;
    return <ControllerScreen onBack={goBack} fullscreen>
      <span ref={rootRef} hidden />
      {awaited ? <><StageWaiting /><ShelfWaiting /></> : !shelves.length ? <div data-gd-store-nothing data-gd-discovery-anchor="home-entry" style={{ padding: '150px 0 40px', maxWidth: 720 }}>
          {online === false ? <StoreEmpty title={standalone ? status.title : tr('Les magasins ne répondent pas','The stores are not answering')} hint={standalone ? status.body : tr('Ils reviendront avec le réseau. Les jeux installés restent jouables.','They will come back with the network. Installed games stay playable.')}>
              {retry}<StoreAction onClick={() => Navigation?.Navigate?.('/library/home')}>{tr('Voir la bibliothèque','See the library')}</StoreAction></StoreEmpty>
            : <StoreEmpty title={tr('Rien de nouveau ici pour l’instant','Nothing new here for now')}><StoreAction onClick={toLocal}>{tr('Tous les jeux','All games')}</StoreAction></StoreEmpty>}</div>
        : <StoreStage stage={stage} french={french} call={passiveRpc} act={() => { const g = stage.engaged(); if (!g) return; const shelf = g.key.split('|')[0], slot = (shelves[Number(shelf.slice(5))]?.items || []).findIndex((x) => x.id === g.card.id); actions(shelf, Math.max(0, slot), () => null).act(g.card); }} />}
      {drawn.map((s, index) => <StoreShelf key={`${index}:${s.title}`} title={s.title} items={s.items} index={index} first={index === 0} reach={discoveryNav.focus.shelf === `home:${index}` ? discoveryNav.focus.slot : 0} open={!!expandedShelves[s.title]} onMore={() => setExpandedShelves(old => ({ ...old, [s.title]: s.items.length }))}
        renderTile={(g, slot, root) => tile(g, slot, root, `home:${index}`)} />)}
      {online === false && shelves.length > 0 && <StorePart name="offline" title={status.title} ><div data-gd-store-local-status><span>{status.body}</span>{retry}</div></StorePart>}
      {offlineCache && later && <StorePart name="kept" title={tr('Sélection de la dernière visite','Selection from your last visit')}><p style={{ margin: 0 }}>{tr('Le catalogue en ligne est occupé pour le moment.','The online catalog is busy for now.')}</p></StorePart>}
      {later && homeLater === -1 && <StoreParts enter={stage.leave}>
        {moods.length > 0 && <StorePart name="moods" title={tr('Parcourir par envie','Browse by mood')}><div data-gd-store-collection><ControllerGrid items={moods} {...PART_GRID}
          renderItem={(item) => <StoreAction key={item.id} data-gd-way={`mood-${item.id}`} onOKActionDescription={tr('Parcourir','Browse')} onClick={(e: any) => { remember(e); browseWay(() => setCollection(item.id)); }}>{storeTitle(item.title)}{item.stale && <small>{collectionNote({ stale: true })}</small>}</StoreAction>} /></div></StorePart>}
        <StorePart name="genres" title={tr('Explorer par catégorie','Explore by category')}><div data-gd-store-secondary>
          {genres.length > 0 && <div data-gd-discovery-anchor="home"><ControllerGrid items={genres.slice(0, 16)} {...PART_GRID}
            renderItem={(name) => <StoreAction key={name} data-gd-way={`genre-${name}`} onOKActionDescription={tr('Parcourir','Browse')} onClick={(e: any) => { remember(e); browseWay(() => setGenre(name)); }}>{genreLabel(name)}{Number(genreCounts[name]) > 0 && ' '}{Number(genreCounts[name]) > 0 && <small>{count(Number(genreCounts[name]))}</small>}</StoreAction>} /></div>}
          {!homeLoading && genres.length === 0 && <p style={{ margin: 0 }}>{tr('Aucune catégorie pour le moment.','No categories for now.')}</p>}
          <div data-gd-discovery-anchor="home-popular" data-gd-store-ways><ControllerGrid items={['popular','recent','random','refresh']} {...PART_GRID}
            renderItem={(way) => way === 'refresh'
              ? <StoreAction key={way} aria-disabled={homeLoading || undefined} onOKActionDescription={tr('Actualiser','Refresh')} onClick={() => { void refreshHome(); }}>{homeLoading ? tr('Actualisation…','Refreshing…') : tr('Actualiser la page','Refresh the page')}</StoreAction>
              : <StoreAction key={way} data-gd-way={way} onOKActionDescription={tr('Parcourir','Browse')} onClick={(e: any) => { remember(e); browseWay(() => setSort(way)); }}>
                  {way === 'popular' ? tr('Sélection recommandée','Recommended selection') : way === 'recent' ? tr('Nouveautés','New releases') : tr('Au hasard','Random')}</StoreAction>} /></div>
          {homeStatus && <p role="status" style={{ margin: 0, fontSize: 'var(--gd-fs-meta,16px)', opacity: .7 }}>{homeStatus}</p>}
        </div></StorePart></StoreParts>}
      {shelves.length > 0 && !(later && homeLater === -1) && <ShelvesFoot />}
    </ControllerScreen>;
  };
  if (fullscreen) return mode === 'browse' ? browsePage() : homePage();

  // ---- the Quick Access panel
  return <ControllerScreen onBack={goBack} onTrigger={mode === 'browse' ? (d: number) => setPage(p => Math.max(0, Math.min(pages - 1 + (hasMore ? 1 : 0), p + d))) : undefined}
    triggerHint={mode === 'browse' ? tr(`Page ${count(page + 1)} sur ${count(pages)}`,`Page ${count(page + 1)} of ${count(pages)}`) : undefined}>
    {header(tr('Sélection','Selection'))}
    <span ref={rootRef} hidden />
    <PanelSection title={tr('Catalogue','Catalog')}><PanelSectionRow><ButtonItem layout="below" onClick={() => openFullscreenStore(() => setMsg(tr('Catalogue plein écran indisponible sur cette version de Steam','The full-screen Catalog is not available on this Steam version')))}>🛍 {tr('Ouvrir en plein écran','Open full screen')}</ButtonItem></PanelSectionRow></PanelSection>
    <div data-gd-store-home-actions data-gd-discovery-anchor="home-entry"><ControllerGrid items={['home','browse','local']} minItemWidth={150} maxColumns={3} fallbackColumns={1} gap={8}
      style={{width:'100%',maxWidth:620}} renderItem={target=><StoreAction key={target} aria-pressed={target==='home'?mode==='home':target==='browse'?mode==='browse':undefined}
        onOKActionDescription={target==='home'?tr('Ouvrir l’accueil du Catalogue','Open the Catalog home'):target==='browse'?tr('Explorer les jeux','Browse games'):tr('Ouvrir le catalogue local','Open the local catalog')}
        onClick={()=>{if(target==='local'||(target==='browse'&&online!==true)){toLocal();return;}setMode(target);setSimilar('');setCollection('');}}>
        {target==='home'?tr('Accueil du Catalogue','Catalog home'):target==='browse'?tr('Explorer les jeux','Browse games'):tr('Catalogue local hors ligne','Offline local catalog')}
      </StoreAction>}/></div>
    {online !== true && <div data-gd-store-local-status><div><b>{localStatus(online,standalone,silent).title}</b><div>{localStatus(online,standalone,silent).body}</div></div>
      {online===false&&!standalone && <Focusable flow-children="row" onButtonDown={linearRowButton} data-gd-store-home-actions><StoreAction aria-disabled={reconnecting||undefined} onClick={retryConnection}>{reconnecting?tr('Connexion au catalogue en ligne…','Connecting to the online catalog…'):tr('Réessayer la connexion','Try connecting again')}</StoreAction>
        <StoreAction onClick={()=>setDiagnosticsOpen(v=>!v)}>{diagnosticsOpen?tr('Masquer les détails','Hide the details'):tr('Détails','Details')}</StoreAction></Focusable>}
    </div>}
    {online===false && <div data-gd-discovery-anchor="offline-local" data-gd-store-home-actions><StoreAction onClick={toLocal}>{tr('Ouvrir le catalogue local','Open the local catalog')}{Number(ctx.catalogInfo?.count)>0?tr(` (${Number(ctx.catalogInfo.count)} jeux)`,` (${Number(ctx.catalogInfo.count)} games)`):''}</StoreAction></div>}
    {diagnosticsOpen && error && <Focusable tabIndex={0} role="group" onActivate={()=>{}} style={{fontSize:'var(--gd-fs-meta,13px)',padding:12}}>{error}</Focusable>}
    {offlineCache && <div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.7}}>{tr('Sélection de la dernière visite : le catalogue en ligne est occupé pour le moment.','Selection from your last visit: the online catalog is busy for now.')}</div>}
    {online === true && mode === 'home' && <>
      {collections.length > 0 && <PanelSection title={tr('Parcourir par envie','Browse by mood')}><div data-gd-store-collection>
        <ControllerGrid items={collections} minItemWidth={220} gap={10} fallbackColumns={1}
          renderItem={(item: any) => {
            const note = collectionNote(item);
            if (!item.available) return <div key={item.id} data-gd-store-collection-off aria-disabled="true">{storeTitle(item.title)}{note && <small>{note}</small>}</div>;
            return <StoreAction key={item.id} onOKActionDescription={tr('Parcourir','Browse')} onClick={() => browseWay(() => setCollection(item.id))}>{storeTitle(item.title)}{note && <small style={{display:'block',opacity:.7}}>{note}</small>}</StoreAction>;
          }} /></div></PanelSection>}
      {homeLoading && <PanelSectionRow>{tr('Chargement des sélections et catégories…','Loading selections and categories…')}</PanelSectionRow>}
      <PanelSection title={tr('Explorer par catégorie','Explore by category')}><div data-gd-store-secondary>
        {!homeLoading && genres.length === 0 && <PanelSectionRow>{tr('Aucune catégorie pour le moment.','No categories for now.')}</PanelSectionRow>}
        {genres.length > 0 && <PanelSectionRow><div data-gd-discovery-anchor="home"><ControllerGrid items={genres.slice(0,6)} minItemWidth={155} gap={7} fallbackColumns={2}
          renderItem={(name) => <StoreAction key={name} onOKActionDescription={tr('Parcourir','Browse')} style={{width:'100%',textAlign:'center'}} onClick={() => chooseGenre(name)}>{genreLabel(name)}{Number(genreCounts[name]) > 0 && ' '}{Number(genreCounts[name]) > 0 && <small style={{display:'block',opacity:.7,fontWeight:400,fontSize:'var(--gd-fs-meta,16px)'}}>{count(Number(genreCounts[name]))}</small>}</StoreAction>} /></div></PanelSectionRow>}
        {/* The count stands under the genre, as a list's note does: a « · » ended one line or began the next. Six genres, then the shelves: sixteen made ten D-pad rows before the first game; the full list is the Genre filter of the page this opens. */}
        {genres.length > 6 && <PanelSectionRow><StoreAction data-gd-discovery-all-genres onClick={() => browseWay(() => setFiltersOpen(true))}>{tr('Tous les genres… (','All genres… (')}{genres.length})</StoreAction></PanelSectionRow>}
        <div data-gd-discovery-anchor="home-popular" data-gd-store-ways><ControllerGrid items={['popular','recent','random','refresh']} minItemWidth={200} maxColumns={4} gap={12} fallbackColumns={1}
          renderItem={(way) => way === 'refresh'
            ? <StoreAction key={way} aria-disabled={homeLoading || undefined} onOKActionDescription={tr('Actualiser','Refresh')} onClick={() => { void refreshHome(); }}>{homeLoading ? tr('Actualisation…','Refreshing…') : tr('Actualiser la page','Refresh the page')}</StoreAction>
            : <StoreAction key={way} onOKActionDescription={tr('Parcourir','Browse')} onClick={() => browseWay(() => setSort(way))}>
                {way === 'popular' ? tr('Sélection recommandée','Recommended selection') : way === 'recent' ? tr('Nouveautés','New releases') : tr('Au hasard','Random')}</StoreAction>} /></div>
        {homeStatus && <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.7}}>{homeStatus}</div></PanelSectionRow>}
      </div></PanelSection>
      {!homeLoading && !home.length && <PanelSection title={tr('Accueil','Home')}><PanelSectionRow>{tr('Les sélections ne sont pas disponibles pour le moment. Le catalogue reste accessible.','Selections are not available for now. Your catalog stays available.')}</PanelSectionRow></PanelSection>}
      {home.map((s,index) => <PanelShelf key={`${index}:${s.title}`} s={s} index={index} limit={expandedShelves[s.title] || 4} onMore={() => setExpandedShelves(old => ({...old,[s.title]:s.items.length}))} renderTile={tile} />)}
    </>}
    {online === true && mode === 'browse' && <>
      <PanelSection title={collection ? tr(`Sélection · ${collectionTitle}`,`Selection · ${collectionTitle}`) : tr("Recherche et filtres","Search and filters")}><StoreFilterStyles/>
        {/* A button at the left, not a field whose button sits at the far right — ▼ from it lands on the first column. */}
        <PanelSectionRow><div data-gd-discovery-anchor="browse"><StoreAction aria-expanded={filtersOpen} style={{width:'auto',minWidth:0,padding:'8px 18px'}} onClick={() => setFiltersOpen(v => !v)}>{filtersOpen ? tr('Masquer les filtres avancés','Hide the advanced filters') : tr('Afficher les filtres avancés','Show the advanced filters')}</StoreAction></div></PanelSectionRow>
        {!filtersOpen && <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.7}}>{collection ? tr('Sélection · changer un filtre pour voir tout le catalogue','Selection · change a filter to see the whole catalog') : tr(`Genre : ${genre === 'all' ? 'Tous' : genreLabel(genre)} · Source : ${source === 'all' ? 'Toutes' : source} · Plateforme : ${platform === 'all' ? 'Toutes' : platform} · Tri : ${SORT_LABELS[sort] || sort}`,`Genre: ${genre === 'all' ? 'All' : genreLabel(genre)} · Source: ${source === 'all' ? 'All' : source} · Platform: ${platform === 'all' ? 'All' : platform} · Sort: ${SORT_LABELS[sort] || sort}`)}</div></PanelSectionRow>}
        <PanelSectionRow><TextField spellCheck={false} label={tr("Rechercher","Search")} value={search} onChange={(e: any) => { setCollection(''); setSearch(String(e.target.value)); setPage(0); }} /></PanelSectionRow>
        {filtersOpen && <ControllerGrid items={[...filters, sorting]} minItemWidth={160} maxColumns={4} fallbackColumns={1} gap={10} renderItem={(f) => <StoreFilterControl key={f.id} label={f.id === 'sort' ? tr('Trier par','Sort by') : f.label} value={f.value} defaultValue={f.all} options={f.options} onChange={f.choose}/>}/>}
        {!!similar && <PanelSectionRow><ButtonItem onClick={() => { toBrowse(); setSimilar(''); setPage(0); }}>{tr('Réinitialiser les jeux similaires','Reset the similar games')}</ButtonItem></PanelSectionRow>}
      </PanelSection>
      <PanelSection title={`${counted(total,'jeu','jeux','game','games')} · ${tr(`page ${count(page + 1)} sur ${count(pages)}`,`page ${count(page + 1)} of ${count(pages)}`)}${busy ? tr(' · chargement…',' · loading…') : ''}`}>
        {error && <PanelSectionRow>{error} · <span data-gd-discovery-anchor="browse-retry"><ButtonItem onClick={retryBrowse}>{tr('Recharger les jeux','Reload the games')}</ButtonItem></span> · <ButtonItem onClick={toLocal}>{tr('Ouvrir le catalogue local','Open the local catalog')}</ButtonItem></PanelSectionRow>}
        {!busy && !error && !rows.length && <PanelSectionRow>{tr('Aucun jeu ne correspond à ces filtres.','No game matches these filters.')}</PanelSectionRow>}
        <ControllerGrid items={rows} gridRef={pageRef} minItemWidth={165} gap={10} fallbackColumns={2} renderItem={(g, i) => tile(g, i)} />
        {/* ▼ from the grid lands on the button that can act (« Suivant », or « Précédent » on the last page); one page: no buttons. */}
        {(pages > 1 || hasMore || page > 0) && <PanelSectionRow><Focusable data-gd-store-pager flow-children="row" onButtonDown={linearRowButton} navEntryPreferPosition={4 as any} style={{display:'flex',gap:8,justifyContent:'center',alignItems:'center'}}>
          <StoreAction aria-disabled={page === 0 || undefined} preferredFocus={!hasMore && page + 1 >= pages && page > 0} style={page===0?{opacity:.45}:undefined} onClick={() => setPage(p => Math.max(0, p - 1))}>{tr('Précédent','Previous')}</StoreAction>
          <span style={{whiteSpace:'nowrap',flexShrink:0,minWidth:64,textAlign:'center'}}>{page + 1} / {pages}</span>
          <StoreAction aria-disabled={(!hasMore && page + 1 >= pages) || undefined} preferredFocus={hasMore || page + 1 < pages} onClick={() => setPage(p => p + ((!hasMore && p + 1 >= pages) ? 0 : 1))}>{tr('Suivant','Next')}</StoreAction>
        </Focusable></PanelSectionRow>}
      </PanelSection>
    </>}
    <div data-gd-store-home-actions><StoreAction onClick={() => setSteamOptionsOpen(value => !value)}>{steamOptionsOpen ? tr('Masquer les options Steam','Hide the Steam options') : tr('Options Steam','Steam options')}</StoreAction></div>
    {steamOptionsOpen && <PanelSection title={tr("Accès Steam","Steam access")}>
      <PanelSectionRow><ButtonItem layout="below" description={tr("Ajoute « Catalogue » sous Bibliothèque dans le menu du bouton Steam : une vraie entrée Steam, utilisable à la manette, qui ouvre le Catalogue en plein écran. Rien n’est modifié si Steam change ce menu.","Adds “Catalog” under Library in the Steam button’s menu: a real Steam entry, usable with the controller, that opens the full-screen Catalog. Nothing is changed if Steam changes this menu.")} onClick={() => void toggleSteamShortcut()}>
        {tr('Raccourci « Catalogue » sous Bibliothèque :','“Catalog” shortcut under Library:')} {settings?.experimental_steam_store_menu ? tr('activé','on') : tr('désactivé','off')}
      </ButtonItem></PanelSectionRow>
      {settings?.experimental_steam_store_menu && shortcutStatus.mainMenuEntry?.reason !== 'entry_rendered' && <PanelSectionRow><ButtonItem layout="below" onClick={() => {
        const scheduled = requestSteamMenuProbe();
        setMsg(scheduled ? tr('Recherche du menu Steam relancée','Steam menu search started again') : tr('Entrée du menu Steam non chargée : recharger les plugins','Steam menu entry not loaded: reload the plugins'));
      }}>{tr('Rechercher le menu Steam maintenant','Look for the Steam menu now')}</ButtonItem></PanelSectionRow>}
      <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.72}}>{tr('Entrée du menu Steam :','Steam menu entry:')} {settings?.experimental_steam_store_menu ? menuStateExplanation(shortcutStatus.mainMenuEntry?.reason || shortcutStatus.reason || '') : tr('désactivée','turned off')}{tr('. Le Catalogue reste ouvert depuis le menu des plugins.','. The Catalog always opens from the plugins menu.')}</div></PanelSectionRow>
      {settings?.experimental_steam_store_menu && shortcutStatus.mainMenuEntry?.reason !== 'entry_rendered' && shortcutStatus.mainMenuProbeState !== 'idle' && <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.72}}>{tr('Fenêtre MainMenu de Steam (lecture seule) :','Steam’s MainMenu window (read only):')} {mainMenuTargetText(shortcutStatus.mainMenuTarget)}{shortcutStatus.mainMenuStructure ? tr(` · Bibliothèque ${shortcutStatus.mainMenuStructure.libraryRows} · Magasin ${shortcutStatus.mainMenuStructure.storeRows} · lignes visibles ${shortcutStatus.mainMenuStructure.visibleRows}/${shortcutStatus.mainMenuStructure.candidates} · cadres ${shortcutStatus.mainMenuStructure.iframeCount}`,` · Library ${shortcutStatus.mainMenuStructure.libraryRows} · Store ${shortcutStatus.mainMenuStructure.storeRows} · visible rows ${shortcutStatus.mainMenuStructure.visibleRows}/${shortcutStatus.mainMenuStructure.candidates} · frames ${shortcutStatus.mainMenuStructure.iframeCount}`) : ''}{tr('. Repris dans le diagnostic exportable.','. Included in the exportable diagnostic.')}</div></PanelSectionRow>}
    </PanelSection>}
  </ControllerScreen>;
}

/** Compatibility with the screen smoke test; hooks execute in the mounted component. */
export function renderCatalogDiscovery(ctx: ScreenCtx) { return <GameSourceDiscoveryScreen {...ctx} />; }
