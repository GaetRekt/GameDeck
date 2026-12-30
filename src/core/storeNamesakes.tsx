/** The other games of the same name in the Catalogue, on the sheet of a game nobody has a picture of: a row of covers where its
 * captures would stand (« Resident Evil dans le Catalogue »). Read once, when such a sheet is open; nothing when they are few. */
import { useEffect, useState } from 'react';
import { Focusable } from '@decky/ui';
import { PAGE, SHEET, SHELF, TILE, wordsHeight } from '../shared/storeLayout';
import { linearRowButton } from '../controllerLinearNav';
import { SheetSection } from './storeSheetCells';
import { Tile, picture, type Card } from './storeTile';
import { bareTitle, gameTitle, oneRowPerGame } from './storeSourceFacts';
import { useStorePages } from './storePage';
import { useShortcutsHere } from './storeTilesLive';
import { steamInstalled } from './catalogHere';
import { tileSteamNumber } from './storeSourceFacts';
import type { EntryDoor } from './storeSheetParts';
import { tr } from './i18n';

/** The least games worth a row. */
const LEAST = 3;
/** The name several games share: what stands before a number, a subtitle, an edition (« RESIDENT EVIL 1 » → « RESIDENT EVIL »). */
export function sharedName(title: string): string {
  const name = gameTitle(title).split(/\s*[:(+–—]|\s-\s|\s(?:\d+|[IVX]{1,4})(?=[\s+&]|$)/)[0].trim();
  return name.length >= 4 ? name : '';
}
/** What the row takes under the cells, its title and its words included: the scene of such a sheet gives it that room. */
export const namesakesRoom = (width: number, scale: number, columns: number) => SHEET.toNext + SHELF.title * scale + SHEET.gap + ((width - 2 * PAGE - (columns - 1) * TILE.gap) / columns) * TILE.ratio + wordsHeight(scale) + SHELF.air;
export function StoreNamesakes({ id, title, genre, door }: { id: string; title: string; /** its first genre as the Catalogue writes it: for a game nobody shares the name of */ genre?: string; door?: EntryDoor }) {
  const name = sharedName(title), { shelf } = useStorePages(), [rows, setRows] = useState<Card[]>([]), [alike, setAlike] = useState(false);
  useEffect(() => {
    let live = true; setRows([]);
    if (!door) return;
    const read = async (query: string, kind: string, keep: (g: Card) => boolean) => { const r = await door.call('get_catalog_browse_page', [query, 0, 24, 'all', true, 'all', kind], 8000);
      return oneRowPerGame<Card>(r?.ok && Array.isArray(r.items) ? r.items : []).filter((g) => g.id !== id && !!picture(g) && keep(g)); }, start = `${bareTitle(name)} `;
    void (async () => {
      let found = name ? await read(name, 'all', (g) => `${bareTitle(g.title)} `.startsWith(start)) : [], kind = false;
      if (found.length < LEAST && genre && live) { found = await read('', genre, () => true); kind = true; }
      if (live && found.length >= LEAST) { setAlike(kind); setRows(found); }
    })().catch(() => undefined);
    return () => { live = false; };
  }, [id, name]);
  const here = useShortcutsHere(rows), fr = tr(true, false);
  if (!rows.length) return null;
  return <SheetSection name="namesakes" title={alike ? tr('Du même genre', 'Of the same kind') : tr(`${name} dans le Catalogue`, `${name} in the Catalog`)}>
    <Focusable flow-children="row" onButtonDown={linearRowButton} data-gd-sheet-namesakes style={{ display: 'grid', gridTemplateColumns: `repeat(${shelf.columns + 1}, minmax(0, 1fr))`, gap: TILE.gap }}>
      {rows.slice(0, shelf.columns + 1).map((g, n) => <Tile key={g.id} game={g} slot={n} open={(x) => door!.open(x)} focus={() => undefined} preferred={false} language={fr ? 'french' : 'english'} here={here.has(g.id) || steamInstalled(tileSteamNumber(g))} />)}
    </Focusable></SheetSection>;
}
