import React from 'react';
import { useSteamLocale } from './core/useSteamLocale';
import { useNativeDownloadsReturn } from './core/nativeDownloadsReturn';
import { useDownloadsFocusRecovery } from './core/downloadsFocusRecovery';
import { SpeedGraph, fmtSpeed, downloadGroups } from './steamDownloadsModel';
import { DOWNLOADS_CSS } from './steamDownloadsStyles';
import { useNativeDownloadsNavigation } from './steamDownloadsNativeNav';
import { DownloadRow, useRowActions } from './steamDownloadsRow';
import { connectSteamDownloadsRuntime, type Runtime, type DownloadPanelProps as PanelProps } from './steamDownloadsContext';
import { tr } from './core/i18n';

/**
 * The compatibility block: used only when the route frame stepped aside (Steam's page collapsed in it) and the
 * global portal placed GameDeck after Steam's last section (steamDownloadsDom.ts). Same lines, same Up/Down in the
 * drawn order as the integrated page (steamDownloadsInline.tsx); Steam keeps its first focus, never autofocus here.
 */
export const GameDeckDownloadsPanel = connectSteamDownloadsRuntime<PanelProps>(DownloadsPanelBody);
function DownloadsPanelBody({ placement, runtime }: PanelProps & { runtime: Runtime }) {
  const { feed, history } = runtime, locale = useSteamLocale(), groups = downloadGroups(feed), items = groups.flatMap(group => group.items);
  const speed = Number(feed.total_speed || 0), showSpeed = speed > 0 || feed.items?.some(item => item.status === 'downloading');
  const panelRef = React.useRef<HTMLElement | null>(null), scopeRef = React.useRef<HTMLElement | null>(null);
  const rowRefs = React.useRef<(HTMLDivElement | null)[]>([]);
  const { remember } = useNativeDownloadsReturn(panelRef, true);
  const actions = useRowActions(runtime, remember);
  // Up/Down are resolved in what Steam draws around the block (its list), the block included.
  React.useLayoutEffect(() => { scopeRef.current = panelRef.current?.closest<HTMLElement>('.gd-downloads-embedded-host')?.parentElement || panelRef.current; });
  useDownloadsFocusRecovery(panelRef, rowRefs, items.length, scopeRef);
  useNativeDownloadsNavigation(scopeRef, items.length);
  return <section className="gamedeck-steam-downloads" ref={panelRef as any} data-gamedeck-downloads-panel="1">
    <style>{DOWNLOADS_CSS}</style>
    <div className="gd-native-heading">
      <div className="gd-native-heading-title"><span>{tr('Catalogue','Catalog')}</span>{placement === 'fallback' && <small>{tr('placement de secours', 'backup placement')}</small>}</div>
      {showSpeed && <div className="gd-native-heading-speed"><SpeedGraph values={history}/><b>↓ {fmtSpeed(speed)}</b></div>}
    </div>
    {!items.length && <div className="gd-download-empty">{tr('Aucun téléchargement du Catalogue en cours.', 'No Catalog download in progress.')}</div>}
    {!!items.length && <div className="gd-grid-list" data-gamedeck-download-entry="1">
      {items.map((item, index) => <React.Fragment key={`entry-${item.kind}-${item.id}`}>
        {groups.filter(group => group.items[0] === item).map(group => <div key={group.label} className="gd-download-section">{group.label} ({group.items.length}){group.note && <small>{group.note}</small>}</div>)}
        <DownloadRow item={item} runtime={runtime} locale={locale} skin={null} place="block" actions={actions} rowRef={el => { rowRefs.current[index] = el; }}/>
      </React.Fragment>)}
    </div>}
  </section>;
}
