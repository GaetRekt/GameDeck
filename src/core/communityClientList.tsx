/** « Clients tiers » in the full-screen Catalogue: the page of « Tous les jeux », the same tiles — the cover of the game the client runs,
 * one line for what the player has of it, its name —, whole rows, nothing cut. The clients the player uses come first. */
import { useRef, useState } from 'react';
import { Focusable } from '@decky/ui';
import { LIST, TILE } from '../shared/storeLayout';
import { CX_LANG, CX_WORDS, cx, cxFont, cxLegend } from '../ui/gd';
import { linearRowButton } from '../controllerLinearNav';
import { StoreAction } from './storeAction';
import { StoreEmpty, StoreListGrid, StoreListPage } from './storeList';
import { TileLine } from './storeTile';
import { launcherCounts, orderLaunchers } from './communityLauncherOrder';
import { counted, tr } from './i18n';

/** The Steam game whose cover stands for a client: the one it runs. Without one (Freedoom, Toontown, Halo Online), the drawn card (ClientCard). */
const COVER_OF: Record<string, number> = { plutonium: 10090, 'cb-launcher': 10180, northstar: 1237970, 'venice-unleashed': 1238820, warsaw: 1238860, openra: 2229840, cncnet: 2229880, oldunreal: 13240 };
export const clientCover = (id: unknown): string => (COVER_OF[String(id)] ? `https://steamcdn-a.akamaihd.net/steam/apps/${COVER_OF[String(id)]}/library_600x900_2x.jpg` : '');
/** The console's one card for what has no picture (NovaHome's fallback, GameDeck's drawn shortcut cards): the place's hue on the
 * ink, lit at the top and darker at the foot, in straight washes (no halo). */
export const CLIENT_CARD = `linear-gradient(165deg, color-mix(in srgb, ${cx.place} 16%, ${cx.ink}) 0%, color-mix(in srgb, ${cx.place} 6%, ${cx.ink}) 55%, ${cx.ink} 100%)`;
/** A client without a cover (Freedoom, Toontown, Halo Online are no Steam game), or whose cover did not load: that card, with
 * the client's name in the hue at the top and the game it brings at the foot — never an empty grey box with a name in a corner. */
function ClientCard({ name, game }: { name: string; game: string }) {
  const title = game || name, tag = game ? name : '';
  return <div data-gd-tile-card style={{ position: 'absolute', inset: 0, boxSizing: 'border-box', display: 'flex', flexDirection: 'column', justifyContent: 'space-between',
    gap: 8, padding: 14, borderRadius: 'inherit', background: CLIENT_CARD, boxShadow: `inset 0 0 0 1px ${cx.line}` }}>
    <span data-gd-tile-card-tag lang={CX_LANG} style={{ fontSize: cxFont('meta'), fontWeight: 700, lineHeight: 1.25, color: cx.place, ...CX_WORDS }}>{tag}</span>
    <b data-gd-tile-card-title lang={CX_LANG} style={{ fontSize: cxFont('title'), fontWeight: 700, lineHeight: 1.15, color: cx.text, ...CX_WORDS }}>{title}</b>
  </div>;
}
/** What the player has of a client, in one line. */
export function clientLine(p: any): { text: string; tone: 'plain' | 'dim' | 'accent'; check?: boolean } {
  const { associated, ready } = launcherCounts(p);
  if (!p?.configurable) return { text: tr('En préparation', 'In preparation'), tone: 'dim' };
  if (associated) return { text: counted(associated, 'jeu', 'jeux', 'game', 'games'), tone: 'plain', check: true };
  if (ready) return { text: p.standalone ? tr(`${ready} à installer`, `${ready} to install`) : tr(`${ready} à associer`, `${ready} to link`), tone: 'plain' };
  return { text: tr('Aucun jeu', 'No game'), tone: 'dim' };
}
function ClientTile({ client, open }: { client: any; open: (id: string) => void }) {
  const [failed, setFailed] = useState(false), cover = failed ? '' : clientCover(client.id), go = () => open(client.id);
  const many = client.base_games?.length > 1, game = String(client.base_games?.[0]?.name || client.game || '').replace(/[™®]/g, '').split(/ · | \(/)[0].trim();
  const runs = many ? tr(`Pour ${client.base_games.length} jeux`, `For ${client.base_games.length} games`) : game;
  const alone = !runs || runs === client.name;
  const one = { overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' as const, fontSize: cxFont('meta'), lineHeight: `calc(${TILE.title / 2}px * ${cx.textScale})` };
  return <Focusable noFocusRing data-gd-store-tile data-gd-launcher-card data-gd-launcher-id={client.id} onActivate={go} onOKButton={go} aria-label={client.name} {...cxLegend({ ok: tr('Ouvrir', 'Open') })} style={{ minWidth: 0, cursor: 'pointer' }}>
    <div data-gd-tile-cover className="cx-item" style={{ width: 'calc(100% - var(--gd-cover-cut, 0px))', aspectRatio: '2 / 3', position: 'relative', overflow: 'hidden', borderRadius: TILE.radius, background: cx.raised, transformOrigin: '50% 100%' }}>
      {cover ? <img src={cover} alt="" decoding="async" draggable={false} onError={() => setFailed(true)} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover' }} />
        : <ClientCard name={String(client.name || '')} game={many || game === client.name ? '' : game} />}
    </div>
    <TileLine line={clientLine(client)} style={{ marginTop: TILE.under }} />
    <div style={{ marginTop: TILE.between, height: `calc(${TILE.title}px * ${cx.textScale})` }}>
      {/* a client that is its own game (Toontown Rewritten) has one line to say: its name may take both, whole */}
      <div data-gd-tile-name style={{ ...one, color: cx.text, ...(alone ? { whiteSpace: 'normal', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical' } : {}) }}>{client.name}</div>
      {alone ? null : <div data-gd-tile-runs style={{ ...one, color: cx.dim }}>{runs}</div>}</div>
  </Focusable>;
}
export function CommunityClientList({ items, loaded, said, refresh, open }: { items: any[]; loaded: boolean; /** what went wrong, else what the page is for */ said: string; refresh: () => void; open: (id: string) => void }) {
  const grid = useRef<HTMLDivElement>(null), clients = orderLaunchers(items);
  // the page's own margins are the list's
  return <div data-gd-client-list style={{ margin: '-24px 0' }}><StoreListPage>
    <Focusable data-gd-store-bar flow-children="row" onButtonDown={linearRowButton} style={{ display: 'flex', alignItems: 'center', gap: 20, height: LIST.control }}>
      <StoreAction data-gd-launcher-refresh onOKActionDescription={tr('Actualiser', 'Refresh')} onClick={refresh} style={{ minHeight: LIST.control, padding: '0 20px', whiteSpace: 'nowrap', flex: '0 0 auto' }}>{tr('Actualiser', 'Refresh')}</StoreAction>
      <span role="status" style={{ fontSize: cxFont('meta'), lineHeight: 1.35, color: cx.dim, flex: '1 1 0', minWidth: 0 }}>{said || tr('Un client relance le mode en ligne d’un jeu déjà installé, ou apporte le sien. Le jeu et ses sauvegardes restent à part.', 'A client brings back the online play of a game already installed, or brings its own. The game and its saves stay apart.')}</span>
      <span style={{ whiteSpace: 'nowrap', fontSize: cxFont('meta'), color: cx.dim }}>{clients.length ? counted(clients.length, 'client', 'clients', 'client', 'clients') : ''}</span>
    </Focusable>
    <StoreListGrid games={clients} gridRef={grid} renderTile={(p: any) => <ClientTile key={p.id} client={p} open={open} />} turn={() => undefined} more={false} first waiting={!loaded} stamp={items}
      empty={<StoreEmpty title={tr('Les clients ne répondent pas', 'The clients are not answering')} hint={said}><StoreAction className="gd-primary-install" onClick={refresh}>{tr('Réessayer', 'Try again')}</StoreAction></StoreEmpty>} />
  </StoreListPage></div>;
}
