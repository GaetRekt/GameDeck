/** ≡ on a game of the Catalogue: its own menu, as in Découvrir — what X and A do, a row to go to, then the Catalogue's settings (≡ used
 * to leave the games for them at once). */
import { Menu, MenuItem, MenuSeparator, showContextMenu } from '@decky/ui';
import { takeSteamFocus } from './steamFocus';
import { openFullscreenSettings } from './storeNavigation';
import { tr } from './i18n';

/** After a menu closed: Steam has given the focus back to the tile by then. */
const MENU_MS = 60;
export type TileMenu = { name: string; /** X's word and what it does; none when it only opens the sheet */ verb?: string; act: () => void; open: () => void;
  /** the rows of the page, by their titles, the one the tile is in, and the first game of each */ rows?: readonly string[]; here?: number; tileOf?: (row: number) => HTMLElement | null };
export function openTileMenu(m: TileMenu, at?: EventTarget | null) {
  const anchor = (at as any) || undefined, view = tr('Voir la fiche', 'View game'), rows = m.rows || [];
  const goTo = () => showContextMenu(<Menu label={tr('Aller à une rangée', 'Go to a row')}>{rows.map((title, n) => <MenuItem key={`${n}:${title}`} selected={n === m.here}
    onSelected={() => { setTimeout(() => { const el = m.tileOf?.(n); if (el) takeSteamFocus(el); }, MENU_MS); }}>{title}</MenuItem>)}</Menu>, anchor);
  showContextMenu(<Menu label={m.name}>
    {m.verb && m.verb !== view ? <MenuItem onSelected={m.act}>{m.verb}</MenuItem> : null}
    <MenuItem onSelected={m.open}>{view}</MenuItem><MenuSeparator />
    {rows.length > 2 ? <MenuItem onSelected={() => { setTimeout(goTo, MENU_MS); }}>{tr('Aller à une rangée', 'Go to a row')}</MenuItem> : null}
    <MenuItem onSelected={() => { openFullscreenSettings(); }}>{tr('Paramètres du Catalogue', 'Catalog settings')}</MenuItem></Menu>, anchor);
}
