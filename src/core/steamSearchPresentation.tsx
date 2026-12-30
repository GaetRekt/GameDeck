import { useRef, type ReactNode } from 'react';
import { Focusable } from '@decky/ui';
import { FaGamepad } from 'react-icons/fa';
import { ControllerGrid } from '../controllerGrid';
import { BusyButton } from '../controllerBusyButton';
import { SearchArtworkImage } from './searchArtworkImage';
import { useSteamSearchNavigation } from './steamSearchNavigation';
import { rememberSearchCard, useSteamSearchFocusReturn } from './steamSearchFocusReturn';
import { tr } from './i18n';
import { gx } from './gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';

const CSS = `
[data-gamedeck-search-panel]{color:inherit;font:inherit;min-width:0}
[data-gd-search-heading]{display:flex;align-items:center;gap:12px;margin:0 0 16px;font-size:16px;font-weight:600}
[data-gd-search-heading] span{font-size:${FS_META};opacity:.6;font-weight:400}
button[data-gd-search-card]{min-width:0!important;min-height:0!important;height:auto!important;position:relative!important;width:100%;padding:0!important;display:block;text-align:left;border:0;background:transparent;color:inherit;font:inherit;border-radius:5px;scroll-margin:76px 20px}
[data-gd-search-card]:focus,[data-gd-search-card].gpfocus{box-shadow:${gx.ring},0 6px 18px color-mix(in srgb,${gx.shade} 27%,transparent);outline:none}
[data-gd-search-media]{display:grid;place-items:center;position:relative;aspect-ratio:460/215;overflow:hidden;border-radius:5px;background:var(--gamedeck-surface,color-mix(in srgb,currentColor 10%,transparent))}
[data-gd-search-image-title]{position:absolute;inset:auto 0 0;z-index:2;pointer-events:none;padding:24px 9px 9px;background:linear-gradient(transparent,color-mix(in srgb,${gx.shade} 87%,transparent));color:${gx.text};text-shadow:0 1px 3px ${gx.shade};font-size:16px;font-weight:650;line-height:1.3;overflow-wrap:break-word;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
[data-gd-search-caption]{display:block;padding:9px 1px 5px;line-height:1.35}
[data-gd-search-status]{display:block;margin-top:4px;font-size:${FS_META};opacity:.7;white-space:nowrap;text-overflow:ellipsis;overflow:hidden}
[data-gd-search-action]{display:block;margin-top:5px;font-size:${FS_META};opacity:.8}
`;

export function SteamSearchCard({ game, busy, message, action, activate }: {
  game: any; busy: boolean; message: string; action: ReactNode; activate: () => void;
}) {
  const raw = Number(game.source_count), count = Number.isSafeInteger(raw) && raw >= 0 ? raw : 0;
  const status = message || (busy ? tr('Préparation…','Preparing…') : game.gamedeck_queued ? tr('En file de téléchargement','Queued for download')
    : game.installed ? tr('Installé','Installed') : Number(game.steam_appid) ? tr('Dans la bibliothèque','In your library')
      : game.discovery_only ? tr(`${count} source${count === 1 ? '' : 's'} annoncée${count === 1 ? '' : 's'}`,`${count} source${count === 1 ? '' : 's'} announced`)
        : tr(`${count} version${count === 1 ? '' : 's'} disponible${count === 1 ? '' : 's'}`,`${count} version${count === 1 ? '' : 's'} available`));
  return <BusyButton data-gd-search-card data-gd-search-id={game.id} busy={busy} onClick={activate} aria-label={`${game.title} · ${status}`}>
    <span data-gd-search-media><FaGamepad aria-hidden="true" style={{ opacity: .3, fontSize: 28 }}/><SearchArtworkImage game={game} fill/><span data-gd-search-image-title data-gd-search-title aria-hidden="true" title={game.title}>{game.title}</span></span>
    <span data-gd-search-caption><span data-gd-search-status title={status}>{status}</span><span data-gd-search-action>{action}</span></span>
  </BusyButton>;
}

export function SteamSearchPanel({ rows, query, renderItem }: { rows: any[]; query: string; renderItem: (row: any) => ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useSteamSearchNavigation(ref, query);
  useSteamSearchFocusReturn(ref, query);
  return <Focusable ref={ref} data-gamedeck-search-panel="1" data-gd-search-layout="inline" flow-children="column"
    onClickCapture={event => rememberSearchCard(ref.current, query, event.target as Element)}>
    <style>{CSS}</style><h2 data-gd-search-heading>{tr('Disponible dans le Catalogue','Available in the Catalog')} <span>{tr(`${rows.length} résultat${rows.length === 1 ? '' : 's'} supplémentaire${rows.length === 1 ? '' : 's'}`,`${rows.length} more result${rows.length === 1 ? '' : 's'}`)}</span></h2>
    <ControllerGrid items={rows} minItemWidth={170} gap={16} maxColumns={7} fallbackColumns={5} renderItem={renderItem}/>
  </Focusable>;
}
