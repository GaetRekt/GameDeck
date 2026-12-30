/** Parts of a game's sheet in the Catalogue drawn as Découvrir draws them (NovaHome, the kit 4.1 sheet):
 * - the console versions of the game, from the console's merged store (nova.stores): ROMDeck's items of the SAME work (the
 *   same IGDB id, never a title alone — Découvrir's linkWorks), each a line of « Autres sources » under « Sur console »;
 *   nothing when ROMDeck is not there, has none, or is late;
 * - « Détails techniques »: the kit's table of facts (a dim label, its value), the same drawing as « À propos du jeu »'s
 *   table — the version installed and the catalogue's reference, where it comes from (the download site is named HERE only),
 *   how many versions, where the information comes from — and « Actualiser les informations » as a line of the kit. */
import { useEffect, useState, type ReactNode } from 'react';
import { cx, cxFont, cxSpace } from '../ui/gd';
import { stores, searchIn, type StoreItem, type StoreSource } from './novaStores';
import { askSteamLive, bareTitle, igdbOf, editionOf, originYear, sameGameRow, steamNameOf, steamNumberOf, workNames } from './storeSourceFacts';
import { gameVersionModel } from './gameVersionModel';
import { counted, tr } from './i18n';

/** A table of facts, as « À propos du jeu » draws it: the labels dim in the meta size, the values in the body's size. */
export function StoreFactTable({ rows, name }: { rows: [ReactNode, ReactNode][]; name?: string }) {
  if (!rows.length) return null;
  return <dl data-gd-fact-table={name || ''} style={{ margin: 0, display: 'grid', gridTemplateColumns: '240px minmax(0, 1fr)', columnGap: cxSpace('l'), rowGap: cxSpace('xs'), maxWidth: 960 }}>
    {rows.map(([label, value], n) => <div key={n} style={{ display: 'contents' }}>
      <dt style={{ fontSize: cxFont('meta'), color: cx.dim, lineHeight: '32px' }}>{label}</dt>
      <dd style={{ margin: 0, fontSize: cxFont('body'), color: cx.text, lineHeight: 1.35, padding: '5px 0', fontVariantNumeric: 'tabular-nums', overflowWrap: 'anywhere' }}>{value}</dd>
    </div>)}
  </dl>;
}

/** The rows of « Détails techniques »: the version and where the reference comes from, the versions offered, the origin of the
 * information. The download site's name is said here only (« Source de la référence »), never elsewhere on the sheet. */
export function technicalRows(game: any, availability: string, provenance: string, language = 'french'): [string, string][] {
  const m = gameVersionModel(game || {});
  const origin = [...new Set([m.source, m.store, m.group].filter(Boolean))].join(' · ');
  // ONE date on the sheet: the game's release is « Sortie » in « À propos du jeu »; here only a date of the release itself
  // (its publication, its upload), never the game's release said a second time (« Date déclarée » under « Sortie »)
  const gameDay = [tr('Date déclarée', 'Declared date'), tr('Sortie du jeu', 'Game release')].includes(String(m.dateLabel || ''));
  const day = m.date && !gameDay ? (() => { const d = new Date(String(m.date)); return Number.isFinite(d.getTime()) ? d.toLocaleDateString(language === 'french' ? 'fr-FR' : 'en-US', { day: 'numeric', month: 'long', year: 'numeric' }) : String(m.date); })() : '';
  return ([
    [tr('État', 'State'), m.status],
    // the installed version only when the game is installed (« Non installé » would say the state again)
    [tr('Version installée', 'Installed version'), game?.installed ? m.current : ''],
    [m.detectedLabel, m.detected],
    [tr('Source de la référence', 'Source of the reference'), origin],
    [m.dateLabel, day],
    [tr('Versions', 'Versions'), availability],
    // where the information comes from, when it is known; nothing said otherwise (never the backstage's « Origine non précisée »)
    [tr('Informations', 'Information'), provenance ? tr(`Origine déclarée : ${provenance}`, `Declared origin: ${provenance}`) : ''],
  ] as [string, string][]).filter(([, v]) => !!v);
}

/** A console version of the game, from ROMDeck through nova.stores. */
export type ConsoleTwin = { source: StoreSource; item: StoreItem };
/** ROMDeck's items of the same work, as Découvrir links them (linkWorks): the same IGDB id, the same edition, a console
 * version out from two years before the game to ten after (Resident Evil 4 of 2005 on PS3 in 2011; never a title alone: a « Black Ops II »
 * of 2026 on PS5 is another release), a console's own game (no PC port, no
 * emulator pack), at most twelve (four consoles are shown: consoleLines). A release that says nothing of its date joins by its
 * very name and edition when the work's dated releases bear that name and no other dated work does (Découvrir's namedWork):
 * Super Mario Galaxy on Switch, a number of its own and no year, is the Wii's game of 2007; Ninja Gaiden, two works, joins nothing. */
export function sameWork(items: StoreItem[], igdb: string | undefined, title: string, year?: number): StoreItem[] {
  if (!igdb) return [];
  const edition = editionOf(title);
  const near = (y?: number) => !year || !y || (y >= year - 2 && y <= year + 10);
  const own = (i: StoreItem) => i.platform !== 'pc' && !i.form && editionOf(i.title) === edition, id = (i: StoreItem) => String(i.keys?.igdb || '');
  const dated = items.filter((i) => own(i) && i.year && id(i)), name = (i: StoreItem) => bareTitle(i.title);
  const named = new Set(dated.filter((i) => id(i) === igdb).map(name).filter((n) => n && dated.every((d) => name(d) !== n || id(d) === igdb)));
  return items.filter((i) => own(i) && (id(i) === igdb ? near(i.year) : !i.year && named.has(name(i)))).slice(0, 12);
}
/** Asks ROMDeck (when it is there) for the game's console versions, by every name the game goes by (workNames: the sheet opened
 *  under a pack's title found none), once per set of names; [] meanwhile and without it. */
export function useConsoleTwins(entry: any, title: string, scope?: any): ConsoleTwin[] {
  const igdb = igdbOf(entry || {}), year = originYear(entry || {});
  const names = workNames({ ...(entry || {}), title: title || entry?.title }), asked = names.join('\n');
  // kept with its game: the same game under one more name (Steam's, told a moment later) has its lines until the answer
  const [twins, setTwins] = useState<{ of?: string; list: ConsoleTwin[] }>({ list: [] });
  useEffect(() => {
    let live = true;
    const rom = stores(scope).find((s) => s.id === 'romdeck');
    if (!rom || !igdb || !names.length) return;
    void Promise.all(names.map((name) => searchIn(rom, name, tr('fr', 'en') as 'fr' | 'en', 24).catch(() => [] as StoreItem[]))).then((found) => {
      const items = [...new Map(found.flat().map((i) => [i.id, i])).values()];
      if (live) setTwins({ of: igdb, list: sameWork(items, igdb, names[0], year).map((item) => ({ source: rom, item })) });
    });
    return () => { live = false; };
  }, [igdb, asked, year]);
  return twins.of === igdb ? twins.list : [];
}
/** The other entries the Catalogue has of the sheet's game (« The Witcher 3: Wild Hunt Remastered » beside « The Witcher 3 Wild
 *  Hunt », both Steam's 292030): the lists show the game once, its sheet gives the versions of each. Read in the local index,
 *  once per game; [] meanwhile, and when the page gives no way to open them. */
export type EntryDoor = { call: (name: string, args: any[], ms: number) => Promise<any>; open: (row: any) => void };
export function useOtherEntries(entry: any, door: EntryDoor | undefined): any[] {
  const [others, setOthers] = useState<any[]>([]);
  const id = /^gd-/.test(String(entry?.id || '')) ? String(entry.id) : '', name = bareTitle(steamNameOf(entry) || entry?.title), wanted = !!door && !!id && !!name;
  useEffect(() => {
    let live = true; setOthers((old) => (old.length ? [] : old));
    if (!wanted) return;
    void (async () => {
      const call = door!.call, lang = tr('french', 'english');
      const [rows] = await Promise.all([call('search_catalog', [name, 12], 8000), askSteamLive(call, [entry], lang, '', 8000)]);
      const names = new Set([name, bareTitle(entry?.title), bareTitle(steamNameOf(entry))]), number = steamNumberOf(entry);
      const near = (Array.isArray(rows) ? rows : []).filter((x: any) => x?.id && x.id !== id
        && ((number > 0 && steamNumberOf(x) === number) || [x.title, x.display_title].some((t) => t && names.has(bareTitle(t)))));
      if (!live || !near.length) return;
      await askSteamLive(call, near, lang, '', 8000);
      if (live) setOthers(near.filter((x: any) => sameGameRow(entry, x)).slice(0, 3));
    })().catch(() => undefined);
    return () => { live = false; };
  }, [id, name, wanted]);
  return others;
}
/** The line of another entry the Catalogue has of the game: « Catalogue · 5 autres versions », ONE action. */
export function entryLine(x: any): { place: string; state: string; verb: string } {
  return { place: tr('Catalogue', 'Catalog'), state: counted(Math.max(1, Number(x?.source_count) || 1), 'autre version', 'autres versions', 'other version', 'other versions'), verb: tr('Voir les versions', 'See the versions') };
}
/** The versions of the game, one line per console as Découvrir says them (« PlayStation 5 · 2 versions »), four consoles at most: the line
 *  is the one to play first (installed), else being installed, else to be had, in ROMDeck's order. */
export function consoleLines(twins: ConsoleTwin[]): { twin: ConsoleTwin; versions: number }[] {
  const rank = (t: ConsoleTwin) => ['installed', 'update', 'installing'].indexOf(String(t.item.state)) + 1 || (t.item.state === 'unavailable' ? 5 : 4);
  const out = new Map<string, { twin: ConsoleTwin; versions: number }>();
  for (const twin of twins) {
    const key = String(twin.item.platform || twin.item.id), was = out.get(key);
    if (!was) out.set(key, { twin, versions: 1 });
    else { was.versions++; if (rank(twin) < rank(was.twin)) was.twin = twin; }
  }
  return [...out.values()].slice(0, 4);
}
/** A console version's line, Découvrir's words: its console, « Dans Consoles · Disponible » (or its state), how many versions, ONE action. */
export function twinLine(t: ConsoleTwin, versions = 1): { place: string; state: string; verb: string; act: () => void } {
  const i = t.item;
  const place = String(i.facts?.[0] || '').slice(0, 40) || (i.platform ? i.platform.charAt(0).toUpperCase() + i.platform.slice(1) : '');
  const state = i.state === 'installed' ? tr('Installé', 'Installed') : i.state === 'update' ? tr('Mise à jour disponible', 'Update available')
    : i.state === 'installing' ? tr('En cours d’installation', 'Installing') : i.state === 'unavailable' ? tr('Indisponible', 'Unavailable') : tr('Disponible', 'Available');
  const playing = i.state === 'installed' || i.state === 'update';
  const act = () => { void Promise.resolve().then(async () => {
    if (playing && typeof t.source.play === 'function' && await t.source.play(i)) return;
    if (!playing && typeof t.source.install === 'function' && await t.source.install(i)) return;
    await t.source.open(i);
  }).catch(() => undefined); };
  return { place, state: [tr('Dans Consoles', 'In Consoles'), state, ...(versions > 1 ? [counted(versions, 'version', 'versions', 'version', 'versions')] : [])].join(' · '), verb: playing ? tr('Jouer', 'Play') : tr('Obtenir dans Consoles', 'Get it in Consoles'), act };
}
