import { StoreAbout, StoreAction, StoreOffer, StoreSheetSection, StoreSheetStop, StoreShots } from './storeAction';
import { StoreScene } from './storeScene';
import { FullSheet } from './storeFullSheet';
/** A game's sheet in the Catalogue: the store's one composition, the same as Découvrir's sheet in NovaHome (kit 4.1 CxSheet,
 * its scene, its ONE main verb, its sections) — so that a game reads the same wherever it opens.
 * Full screen, what matters is there as it opens: the scene (storeSheetScene), four cells — the ways to have the game with what they
 * cost, then sure facts (storeSheetCells) —, four captures, and the title of « À propos du jeu ». Under it:
 * - « Autres sources »: the ways past the fourth, each a line with its place, its state and ONE action (a CxOffer line);
 * - « Pour ce jeu »: the other verbs (its page in the library, similar games, an update set aside, favourites…);
 * - « À propos du jeu »: the description in the body's size, 600 px wide at most (65 to 75 signs a line), in the language of
 *   Steam or not at all (NovaHome's rule: Steam's own text when it is in that language, else a source's in that language),
 *   never in capitals; the table of facts beside it, with NovaHome's labels and dates (« Presse », « 24 mars 2023 »).
 * - « Captures »: ONE stop of the focus, four pictures of the game itself; A enlarges them, ◀ ▶ go from one to the next.
 * - The friends who own it, then « Détails techniques », folded (versions, where the information comes from).
 * Full screen (`onClose`): the kit's frame — LB / RB taken and doing nothing, ▲ on a cell an edge, B closing it and
 * giving the focus back to the tile (no Y to Steam's store: Découvrir's). In the Quick Access panel and in
 * the managed library: a lower scene (storeScene), the verbs as buttons in a row, then the same parts. */
import { Focusable, GamepadButton, Navigation } from '@decky/ui';
import { cx, cxFont } from '../ui/gd';
import { InstallationProgress, installationMessage } from './installationProgress';
import { useEffect, useState } from 'react';
import type { ReactNode, RefObject } from 'react';
import { transferSummary, actionableTransferError, transferProgress } from './transferUx';
import { storeGameModel, textLanguage } from './storeGameModel';
import { StoreFactTable, entryLine, technicalRows, consoleLines, twinLine, useConsoleTwins, useOtherEntries, type EntryDoor } from './storeSheetParts';
import { entryDetails, withSteamNumber } from './storeSourceFacts';
import { aboutShown, sizeRange } from './storeFactsRule';
import { SteamFriendsPanel } from './steamFriendsPanel';
import { useGameSheetMetadata } from './useGameSheetMetadata';
import { fillSheetMetadata } from './gameSheetMetadata';
import { localizedDisplayCard } from './localizedSheetMetadata';
import { openSteamShotViewer } from './steamShotViewer';
import { steamInstalled } from './catalogHere';
import { ownedInSteamLibrary } from './steamOwnership';
import { namedCover } from './namedCovers';
import { tr } from './i18n';

/** The words of the store's places (ui/charter.ts CX_STORE_WORDS, charter § 9), written here as the kit says them — a test
 * compares both. */
export const SHEET_WORDS = {
  about: () => tr('À propos du jeu', 'About the game'),
  others: () => tr('Autres sources', 'Other sources'),
  shots: () => tr('Captures', 'Screenshots'),
};
/** How much of a description is shown before « Lire la suite ». */
export const ABOUT_SHOWN = 900;
/** How many screenshots the sheet's row shows (the viewer has them all, 12 at most). */
export const SHOTS_SHOWN = 4;

/** A verb of a game's sheet: the first is the main button, the others lines of « Pour ce jeu » (`place` its name there,
 * `note` its state; `words` the button's words). */
export type SheetVerb = { id: string; words: ReactNode; verb: string; onActivate: () => void; disabled?: boolean; place?: string; note?: string; /** Steam downloads it */ coming?: boolean; /** its last try failed */ again?: boolean };

function versionCount(game: any, enriched?: any): number {
  const raw = Array.isArray(enriched?.sources) ? enriched.sources.filter((row: any) => row && typeof row === 'object').length : Number(game?.source_count || 0);
  return Number.isFinite(raw) ? Math.max(0, Math.floor(raw)) : 0;
}
/** How many versions the page can offer: the local releases once resolved, else what the catalogue announces.
 * One word, « version », and no internal name (« Discovery ») on the page. */
export function storeAvailabilityLabel(game: any, enriched?: any, _discovery = true): string {
  const count = versionCount(game, enriched);
  return count > 1 ? tr(`Disponible en ${count} versions`,`Available in ${count} versions`) : count === 1 ? tr('Disponible en 1 version','Available in 1 version') : tr('Aucune version disponible','No version available');
}
/** The scene's line of the main offer, as Découvrir's: « Catalogue · Installé », « Catalogue · Disponible · 46 versions · de 34 à
 * 74 Go » — the versions and their sizes as the Catalogue tells them to the merged store (entryDetails), the same words. */
export function sceneLead(state: ReactNode, game: any, enriched?: any): ReactNode {
  const place = tr('Catalogue', 'Catalog');
  const entry = enriched || game || {};
  if (entry.installed && state !== undefined && state !== null && state !== '') return typeof state === 'string' ? `${place} · ${state}` : <>{place} · {state}</>;
  const fr = tr(true, false);
  const d: any = entryDetails(String(entry.id || ''), entry, fr ? 'fr' : 'en');
  const count = Number(d.versions) || versionCount(game, enriched);
  if (count <= 0 && !entry.installed) return `${place} · ${tr('Aucune version disponible', 'No version available')}`;
  const said = typeof state === 'string' && state ? state : tr('Disponible', 'Available');
  return [place, said, count > 1 ? `${count} versions` : '', sizeRange(d.size, fr)].filter(Boolean).join(' · ');
}

/** The scene's quality line as Découvrir's (its reviews first): pieces joined by « · » while the line stays one line of the
 * scene (76 signs); a piece that would make it longer is left out, never cut. */
export function sceneLine(parts: string[], room = 76): string {
  const out: string[] = [];
  for (const p of parts) { if (!p) continue; if ([...out, p].join(' · ').length <= room || !out.length) out.push(p); }
  return out.join(' · ');
}

/** The description to show: the first known in the language of Steam — Steam's own text in that language (never the one
 * it gives « the same as in English » on a French console), else a source's that does not read in the other language; ''
 * when there is none (« la langue de Steam ou rien », NovaHome's rule). */
export function aboutInLanguage(descriptions: string[], french: boolean, steam?: { text?: string; sameAsEnglish?: boolean }): string {
  for (const d of descriptions) {
    if (steam?.text && d === steam.text) { if (!(french && steam.sameAsEnglish)) return d; continue; }
    const l = textLanguage(d);
    if (french ? l !== 'en' : l !== 'fr') return d;   // a text too short to say its language is kept
  }
  return '';
}

/** ▲ on the row of actions is the sheet's top edge: the focus never leaves the sheet for the Catalogue's search above it. */
export function sheetTopEdge(event: any): boolean {
  return Number(event?.detail?.button) === Number((GamepadButton as any)?.DIR_UP ?? 9);
}

/** The screenshots enlarged: Steam's thumbnails (600 × 338) asked at 1920 × 1080. */
const bigShot = (u: string) => u.replace(/\.600x338\.jpg/, '.1920x1080.jpg');

/** The game's state in Steam's library: 'installed', 'owned' (really: steamOwnership), else ''. */
export const steamLibraryState = (appid: unknown, scope: any = globalThis): '' | 'owned' | 'installed' =>
  steamInstalled(appid, scope) ? 'installed' : ownedInSteamLibrary(appid, scope?.appStore) ? 'owned' : '';

export function StoreGamePresentation({ game: gameGiven, enriched: enrichedGiven, discovery = false, verbs, verbsRef, notes, actions, activity, refresh, informationActions, trailer = false, state, onClose, steamIsMain = false, hereLine, hereBy, entries }: { game: any; enriched?: any; discovery?: boolean;
  /** the sheet's verbs, the main one first */ verbs?: SheetVerb[]; /** the box of the verbs (its page finds its document and its first control there) */ verbsRef?: RefObject<HTMLDivElement>;
  /** a line under the main verb (why it cannot install, an error) */ notes?: ReactNode;
  /** controls drawn as they are under the verbs (a bench's) */ actions?: ReactNode; activity?: any;
  /** « Actualiser les informations » in « Détails techniques »: its work and whether it runs */ refresh?: { run: () => void; busy?: boolean };
  /** what the sheet's owner adds to « Détails techniques » (the managed library's category and note) */ informationActions?: ReactNode;
  /** the main verb is Steam's own (a game owned on Steam): « Autres sources » does not say it again */ steamIsMain?: boolean;
  trailer?: boolean; state?: ReactNode;
  /** the other entries the Catalogue has of the same game (its other versions): how they are read, and opened */ entries?: EntryDoor;
  /** the console has the game already by another way (catalogHere.hereLead): the scene's line says who installed it */ hereLine?: string; hereBy?: 'steam' | 'shortcut';
  /** full screen: the sheet is the kit's frame, B calls this */ onClose?: () => void }) {
  const [expanded, setExpanded] = useState(false), [technical, setTechnical] = useState(false);
  // THE Steam game of the row, the one its tiles and the merged store show (steamNumber.withSteamNumber): a package has none,
  // a number Steam gave to another game since is Steam's live one, and the old number's facts are left out
  const game = withSteamNumber(gameGiven), enriched = withSteamNumber(enrichedGiven);
  const remote=useGameSheetMetadata({...game,...enriched,store_appid:enriched?.store_appid||game?.store_appid},discovery);
  const display=enriched||remote.localized?.ok||Object.keys(remote.presentation).length?{...enriched,enrichment:fillSheetMetadata(enriched?.enrichment,remote.presentation,remote.localized)}:enriched;
  // Steam's own words are on their way: their places are kept, nothing is written that they would replace (5 s at most: Steam's two answers take three on a cold start)
  const [late, setLate] = useState(false), waiting = !!onClose && remote.settled === false && !late;
  useEffect(() => { if (remote.settled !== false) return; const t = setTimeout(() => setLate(true), 5000); return () => clearTimeout(t); }, [remote.settled]);
  const appid=Number(game?.store_appid || enriched?.store_appid || 0) >>> 0;
  const model = storeGameModel(localizedDisplayCard(game,remote.localized), localizedDisplayCard(display,remote.localized), discovery,remote.language,remote.localized);
  const twins = useConsoleTwins(enriched || game, String(enriched?.title || game?.title || ''));
  const others = useOtherEntries(enriched, entries);
  const abroad = !!model.inEnglish, about = model.about || model.inEnglish;   // no text in French: the English one, and it is said
  // under its cells the full-screen sheet has the room for Steam's own page of the game: its scene has said the short text already
  const page = onClose && (model.steamLong || model.steamEnglish) ? aboutShown(abroad ? model.steamEnglish : model.steamLong, false, [], !abroad && tr(true, false), ABOUT_SHOWN, model.title) : '';
  const told = page.length > about.length ? page : about, long = told.length > ABOUT_SHOWN;
  const shown = (expanded || !long ? told : told.slice(0, ABOUT_SHOWN).replace(/\s+\S*$/, '') + '…').split('\n').filter(Boolean);
  const shots = model.screenshots.slice(0, 12);
  const [main, ...more] = (verbs || []).filter(Boolean);
  const art = { ...game?.artwork, ...enriched?.artwork, ...(model.hero ? { hero: model.hero } : {}), ...(model.cover ? { cover: model.cover } : namedCover(model.title) ? { cover: namedCover(model.title) } : {}), ...(model.steamHero ? { steam_hero: model.steamHero } : {}) };
  const scene = onClose ? null : <StoreScene title={model.title} art={art} appid={appid} logos={model.logos} trailer={trailer} lead={hereLine || sceneLead(state, game, enriched)} facts={model.sceneFacts}
    qualities={model.qualities} />;
  const verbsShown = verbs?.length ? <Focusable ref={verbsRef as any} data-gd-game-actions flow-children="row" onGamepadDirection={sheetTopEdge} style={{ display: 'flex', flexWrap: 'wrap', gap: 12, marginTop: 16 }}>
      {verbs.map((v, n) => <StoreAction key={v.id} data-gd-sheet-action={v.id} className={n === 0 ? 'gd-primary-install' : undefined} aria-disabled={v.disabled || undefined}
        onOKActionDescription={v.verb} onClick={() => { if (!v.disabled) v.onActivate(); }}>{v.words}</StoreAction>)}
    </Focusable> : null;
  // Steam's line: the player's own library only — installed there, or owned → « Dans votre bibliothèque · Pas installé » and
  // « Installer avec Steam » (its page in the library). Never Steam's store (a price, a promotion, « Voir sur Steam »): the Catalogue
  // says its sources, Découvrir is the store that says Steam's offer.
  const library = steamLibraryState(appid);
  const steamRow = appid && !steamIsMain && library
    ? <StoreOffer id="steam-store" place={tr('Bibliothèque Steam','Steam library')} state={library === 'installed' ? tr('Installé','Installed') : tr('Dans votre bibliothèque · Pas installé','In your library · Not installed')}
      verb={library === 'installed' ? tr('Voir la page du jeu','See the game page') : tr('Installer avec Steam','Install with Steam')}
      onActivate={() => { try { (globalThis as any).Navigation?.Navigate?.(`/library/app/${appid}`) ?? Navigation.Navigate(`/library/app/${appid}`); } catch { /* stays */ } }} />
    : null;
  const about_ = (shown.length > 0 || model.facts.length > 0) && <StoreSheetStop name="about" ok={long ? (expanded ? tr('Réduire','Show less') : tr('Lire la suite','Read more')) : undefined} onActivate={long ? () => setExpanded(v => !v) : undefined}>
    <StoreAbout paragraphs={shown} facts={model.facts} english={abroad} /></StoreSheetStop>;
  const running = activity && <StoreSheetStop name="activity"><div data-gd-store-fact="activity"><strong>{installationMessage(activity) || tr('Téléchargement et installation','Download and install')}</strong>
    <p>{transferSummary(activity)}</p><InstallationProgress row={activity} value={transferProgress(activity)} />
    {activity.error && <p role="alert">{actionableTransferError(activity.error)}</p>}
  </div></StoreSheetStop>;
  // the versions and where the information comes from, the kit's table (the download site named here only): asked for,
  // never in the way (releases are the installation chooser's)
  const details = <>
    <StoreSheetStop name="technical" ok={technical ? tr('Masquer','Hide') : tr('Afficher','Show')} onActivate={() => setTechnical(v => !v)}>
      <div data-gd-game-technical aria-expanded={technical}>{tr('Versions, sources et origine des informations','Versions, sources and where the information comes from')}</div>
    </StoreSheetStop>
    {technical && <StoreSheetStop name="versions"><div data-gd-store-fact="versions">
      <StoreFactTable name="technical" rows={technicalRows(enriched || game, storeAvailabilityLabel(game,enriched,discovery), model.provenance, remote.language || 'french')} />
      {model.uncertain && <p style={{ margin: '12px 0 0', fontSize: cxFont('meta'), color: cx.dim }}>{tr('Identité incertaine : vérifier le jeu et la source avant l’installation.','Uncertain identity: check the game and the source before installing.')}</p>}
      <p style={{ margin: '12px 0 0', fontSize: cxFont('meta'), color: cx.dim, maxWidth: cx.measure }}>{tr('La version et la source se choisissent au moment d’installer ou de mettre à jour le jeu. Une information absente ne signifie pas que la fonctionnalité est indisponible.','The version and the source are chosen when installing or updating the game. Missing information does not mean the feature is unavailable.')}</p>
    </div></StoreSheetStop>}
    {technical && informationActions}
    {technical && refresh && <div style={{ marginTop: 8 }}><StoreOffer id="refresh" place={tr('Informations du jeu','Game information')} state={refresh.busy ? tr('Recherche en cours…','Looking it up…') : tr('Description, genres et images','Description, genres and pictures')}
      verb={refresh.busy ? undefined : tr('Actualiser','Refresh')} off={refresh.busy} onActivate={refresh.busy ? undefined : refresh.run} /></div>}
  </>;
  const enlarge = () => { openSteamShotViewer(shots.map(bigShot), 0, typeof document !== 'undefined' ? document.activeElement : null); };
  if (!onClose) return <article data-gd-game-page data-gd-game-sheet="panel">{scene}
    {verbsShown}
    {actions && <Focusable data-gd-game-actions-more flow-children="column" onGamepadDirection={sheetTopEdge}>{actions}</Focusable>}
    {notes}
    {running}
    {(steamRow || twins.length > 0 || others.length > 0) && <StoreSheetSection name="others" title={SHEET_WORDS.others()}>
      {/* Découvrir's lines (place · state · key figure · ONE action): Steam's store, then the console versions ROMDeck has */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {twins.length > 0 && (steamRow || others.length > 0) && <div data-gd-offer-group="" style={{ fontSize: cxFont('meta'), color: cx.dim, margin: '0 0 4px' }}>{tr('Sur PC', 'On PC')}</div>}
        {steamRow}
        {others.map((x) => <StoreOffer key={x.id} id={`entry-${x.id}`} {...entryLine(x)} onActivate={() => entries?.open(x)} />)}
        {twins.length > 0 && <div data-gd-offer-group="" style={{ fontSize: cxFont('meta'), color: cx.dim, margin: steamRow || others.length > 0 ? '16px 0 4px' : '0 0 4px' }}>{tr('Sur console', 'On console')}</div>}
        {consoleLines(twins).map(({ twin: t, versions }) => { const w = twinLine(t, versions); return <StoreOffer key={t.item.id} id={`console-${t.item.id}`} place={w.place} state={w.state} verb={w.verb} onActivate={w.act} />; })}
      </div>
    </StoreSheetSection>}
    {about_ && <StoreSheetSection name="about" title={SHEET_WORDS.about()}>{about_}</StoreSheetSection>}
    {shots.length > 0 && <StoreSheetSection name="shots" title={SHEET_WORDS.shots()}>
      <StoreSheetStop name="shots" art ok={tr('Agrandir','Enlarge')} onActivate={enlarge}><StoreShots shots={shots} title={model.title} /></StoreSheetStop>
    </StoreSheetSection>}
    <SteamFriendsPanel appId={appid} kit={false}/>
    <StoreSheetSection name="info" title={tr('Détails techniques','Technical details')}>{details}</StoreSheetSection>
  </article>;

  return <FullSheet title={model.title} art={art} appid={appid} shots={shots} model={model} main={main} more={more} notes={notes} actions={actions} activity={activity} running={running} game={game} enriched={enriched} awaited={enrichedGiven === undefined} waiting={waiting}
    state={hereLine || ((enriched || game)?.installed && typeof state === 'string' ? state : '')} hereBy={hereBy} steamIsMain={steamIsMain} library={library} sold={!!steamRow} others={others} door={entries} openOther={entries?.open} twins={twins} trailer={trailer} aboutText={about} abroad={abroad} aboutStop={about_ || null}
    details={details} enlarge={enlarge} verbsRef={verbsRef} onClose={onClose} />;
}
