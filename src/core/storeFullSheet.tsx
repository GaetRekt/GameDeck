/** A game's sheet over the whole screen, as Découvrir's: what matters is there as it opens — the scene (storeSheetScene), four cells (the
 * ways to have the game with what they cost, then sure facts: storeSheetCells), four captures, and the title of what comes next. Under
 * them: the whole text and its table, the ways past the fourth, the game's other verbs, the friends who own it, the technical details.
 * Its frame is the kit's (CxSheet: B, LB / RB taken, the focus given back to the tile). */
import { useState, type ReactNode, type RefObject } from 'react';
import { Focusable, Navigation } from '@decky/ui';
import { SHEET } from '../shared/storeLayout';
import { orderWays, sheetWays as keptWays, wayMine, type Way } from '../shared/storeOffers';
import { preferPlace } from './gameWays';
import { SheetCells, SheetSection, SheetShots, ShotsWaiting, CELLS, sheetCells, type SheetWay } from './storeSheetCells';
import { SheetScene } from './storeSheetScene';
import { mainWay, sheetFacts, sheetSceneFacts, verbWay } from './storeSheetWords';
import { StoreNamesakes, namesakesRoom } from './storeNamesakes';
import { StoreOffer, StoreSheet, StoreSheetStop } from './storeAction';
import { SteamFriendsPanel } from './steamFriendsPanel';
import { consoleLines, entryLine, twinLine, type ConsoleTwin, type EntryDoor } from './storeSheetParts';
import type { SheetVerb } from './storeGamePresentation';
import { useStorePages } from './storePage';
import { takeSteamFocus } from './steamFocus';
import { transferProgress } from './transferUx';
import { tr } from './i18n';

export type FullSheetProps = { title: string; art: any; appid: number; shots: string[]; model: any; main?: SheetVerb; more: SheetVerb[]; notes?: ReactNode; actions?: ReactNode; activity?: any; running?: ReactNode; game: any; enriched?: any;
  /** the catalogue's entry is not there yet */ awaited: boolean; /** what Steam's store has of the game is on its way: its places are kept */ waiting?: boolean; /** « Installé · Version 1.2 », when the console has the game */ state?: string; hereBy?: 'steam' | 'shortcut'; steamIsMain: boolean;
  /** what Steam's library has of it, and whether its line is shown */ library: '' | 'owned' | 'installed'; sold: boolean; others: any[]; openOther?: (row: any) => void; door?: EntryDoor; twins: ConsoleTwin[]; trailer: boolean;
  aboutText: string; /** … and it is in English, for want of a French one */ abroad?: boolean; aboutStop: ReactNode; details: ReactNode; enlarge: () => void; verbsRef?: RefObject<HTMLDivElement>; onClose: () => void };

/** A second verb that is a way to have the game (the Catalogue beside a game owned on Steam, « Jouer » while its update comes): a cell. */
const isWay = (v: SheetVerb) => v.id === 'install' || v.id === 'play';
/** The ways to have the game, in the store's one order (src/shared/storeOffers.ts): the sheet's own verb is the first, what X does on its
 * tile; then the Catalogue when Steam has the game already, Steam's store, the Catalogue's other entries, the consoles. */
export function sheetWays(p: FullSheetProps): SheetWay[] {
  // Steam's library only (the game installed or owned there): the Catalogue never offers Steam's store, Découvrir does
  const fr = tr(true, false), steam = { id: 'steam-store', icon: 'steam' as const, place: tr('Bibliothèque Steam', 'Steam library') };
  const toLibrary = () => { try { (globalThis as any).Navigation?.Navigate?.(`/library/app/${p.appid}`) ?? Navigation.Navigate(`/library/app/${p.appid}`); } catch { /* stays */ } };
  const o = { entry: { ...p.game, ...p.enriched }, here: p.hereBy, activity: p.activity, percent: p.activity ? Math.round(transferProgress(p.activity)) : undefined, fr, waiting: p.awaited };
  const again = p.more.find(isWay);
  const main: SheetWay[] = p.main ? [{ ...mainWay(p.main, o), way: verbWay(p.main, { here: p.hereBy, running: !!p.activity && p.activity.blocksInstall !== false }) }] : [];
  const others: SheetWay[] = [
    ...(again ? [{ ...mainWay(again, { ...o, activity: undefined }), id: again.id, way: verbWay(again, { here: p.hereBy }) }] : []),
    ...(!p.sold || !p.library ? [] : [{ ...steam, verb: tr('Voir dans la bibliothèque', 'View in library'), detail: p.library === 'installed' ? tr('Installé', 'Installed') : tr('Possédé, s’installe depuis sa page', 'Owned, installs from its page'), act: toLibrary, way: { place: 'steam', state: p.library } as const }]),
    ...p.others.map((x) => { const l = entryLine(x); return { id: `entry-${x.id}`, icon: 'catalog' as const, place: l.place, verb: l.verb, detail: l.state, act: () => p.openOther?.(x), way: { place: 'other', state: 'available' } as const }; }),
    ...(p.waiting ? [] : consoleLines(p.twins)).map(({ twin, versions }) => { const w = twinLine(twin, versions), plays = twin.item.state === 'installed' || twin.item.state === 'update';
      return { id: `console-${twin.item.id}`, icon: 'console' as const, place: w.place, verb: plays ? tr('Jouer', 'Play') : tr('Obtenir', 'Get'), legend: w.verb, detail: w.state.replace(/^([^·]+) · (?:Disponible|Available)/, '$1'), act: w.act, way: { place: 'consoles', state: String(twin.item.state || 'available') as Way['state'] } as const }; }),
  ];
  const wayOf = (w: SheetWay): Way => w.way || { place: 'other', state: 'available' };
  // the player's preferred source: got there first, as X on its tile
  const like = preferPlace(), all = like !== 'auto' && main[0]?.way?.state === 'available' ? orderWays([...main, ...others], wayOf, like) : [...main, ...orderWays(others, wayOf, like)];
  const kept = keptWays(all, wayOf, !!main.length && wayMine(wayOf(main[0])) && wayOf(main[0]).state === 'installed');
  return kept;
}

export function FullSheet(p: FullSheetProps) {
  const { sheet, shelf, window: win } = useStorePages(), { model } = p, [boxed, setBoxed] = useState(false);
  // the capture shown whole in the scene is not said again under the cells
  const shots = boxed ? p.shots.slice(1) : p.shots;
  const { waiting } = p, ways = sheetWays(p), facts = waiting ? [] : sheetFacts(model.parts, model.genres);
  // one fact alone is its cell's: neither the scene nor « À propos du jeu » says it again
  const single = facts.length === 1 && ways.length < CELLS, sceneFacts = single ? [] : sheetSceneFacts(model.parts, model.genres), about = single && !p.aboutText ? null : p.aboutStop;
  const toRest = () => { const el = p.verbsRef?.current?.closest('[data-cx-sheet]')?.querySelector<HTMLElement>('[data-cx-sheet-section="others"] [data-cx-offer]'); if (el) takeSteamFocus(el); };
  const cells = sheetCells(ways, facts, toRest), spare = facts.filter((f) => !cells.facts.includes(f));
  // no Y « Page du Magasin Steam »: Steam's store is Découvrir's, never the Catalogue's
  const owned = p.steamIsMain && !p.hereBy ? tr('Possédé sur Steam, pas encore installé', 'Owned on Steam, not installed yet') : '';
  const more = p.more.filter((v) => !isWay(v));
  const lines = (list: ReactNode) => <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>{list}</div>;
  return <StoreSheet onClose={p.onClose} label={p.title} main={null} scene={<div data-gd-game-page data-gd-game-sheet="kit">
    <SheetScene title={p.title} art={p.art} appid={p.appid} shots={p.shots} onBoxed={setBoxed} less={boxed && !waiting && !p.shots.length ? Math.max(0, namesakesRoom(win.width, win.scale, shelf.columns + 1) - (sheet.limit - sheet.offersFoot)) : 0} logos={model.logos} trailer={p.trailer} state={p.state || owned || undefined} gone={p.main?.id === 'repair'} waiting={waiting} facts={sceneFacts} abroad={p.abroad} about={p.aboutText.replace(/\s*\n+\s*/g, ' ')} /></div>}>
    <div ref={p.verbsRef} data-gd-sheet-verbs><SheetCells ways={cells.ways} facts={cells.facts} waiting={waiting} legend={{ cancel: tr('Retour', 'Back'), lb: '', rb: '' }} /></div>
    {(p.notes || p.actions || p.running) && <div data-gd-sheet-notes>{p.actions && <Focusable data-gd-game-actions-more flow-children="column">{p.actions}</Focusable>}{p.notes}{p.running}</div>}
    {waiting ? <div style={{ marginTop: SHEET.toShots }}><ShotsWaiting height={sheet.shot} /></div> : shots.length > 0 && <div style={{ marginTop: SHEET.toShots }}><StoreSheetStop name="shots" art ok={tr('Agrandir', 'Enlarge')} onActivate={p.enlarge}><SheetShots shots={shots} facts={spare} title={p.title} height={sheet.shot} /></StoreSheetStop></div>}
    {!waiting && boxed && !p.shots.length && !p.awaited && <StoreNamesakes id={String((p.enriched || p.game)?.id || '')} title={p.title} genre={String(((p.enriched || p.game)?.genres || [])[0] || '')} door={p.door} />}
    {waiting ? <SheetSection name="waiting" title={tr('À propos du jeu', 'About the game')}>{null}</SheetSection> : about && <SheetSection name="about" title={tr('À propos du jeu', 'About the game')}>{about}</SheetSection>}
    {cells.rest.length > 0 && <SheetSection name="others" title={tr('Autres sources', 'Other sources')}>{lines(cells.rest.map((w) => <StoreOffer key={w.id} id={w.id} place={w.place} state={w.detail} figure={w.figure ? [{ text: w.figure }] : undefined} verb={w.legend || w.verb} onActivate={w.act} />))}</SheetSection>}
    {more.length > 0 && <SheetSection name="more" title={tr('Pour ce jeu', 'For this game')}>{lines(more.map((v) => <StoreOffer key={v.id} id={`verb-${v.id}`} place={v.place || v.words} state={v.note} verb={v.verb} off={v.disabled} onActivate={v.onActivate} />))}</SheetSection>}
    <SteamFriendsPanel appId={p.appid} kit />
    <SheetSection name="info" title={tr('Détails techniques', 'Technical details')}>{p.details}</SheetSection>
  </StoreSheet>;
}
