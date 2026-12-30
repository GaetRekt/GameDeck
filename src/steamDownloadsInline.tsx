import React from 'react';
import { createPortal } from 'react-dom';
import { useSteamLocale } from './core/useSteamLocale';
import { useNativeDownloadsReturn } from './core/nativeDownloadsReturn';
import { useDownloadsFocusRecovery } from './core/downloadsFocusRecovery';
import { useFocusHandoff } from './core/focusHandoff';
import { onCapture } from './core/inputBus';
import { useNativeDownloadsNavigation } from './steamDownloadsNativeNav';
import { useDownloadsLayout, type Layout } from './steamDownloadsPlacement';
import { downloadPlaces, steamNewestCompleted } from './steamDownloadsPlaces';
import { DownloadRow, useRowActions } from './steamDownloadsRow';
import { DownloadsHero } from './steamDownloadsHero'; import { DownloadsIdle } from './steamDownloadsIdle';
import type { Transfer } from './steamDownloadsModel';
import { connectSteamDownloadsRuntime, type Runtime } from './steamDownloadsContext';
import { tr } from './core/i18n';

type Props = { pageRef: React.MutableRefObject<HTMLDivElement | null> };
const cx = (...names: (string | undefined | false)[]) => names.filter(Boolean).join(' ');

/** A section heading drawn with the classes of Steam's own (« Scheduled (1) »), for a section Steam does not draw. */
function Heading({ layout, label, count }: { layout: Layout; label: string; count: number }) {
  const h = layout.skin.head;
  return <h3 className={cx(h?.h3, 'gd-dl-heading')}><div className={cx(h?.labelBox, 'gd-dl-heading-label')}><span className={h?.label}>{label}&nbsp;</span><span className={h?.count}>({count})</span></div><div className={cx(h?.line, 'gd-dl-heading-line')}/></h3>;
}

/**
 * GameDeck's transfers INSIDE Steam's Downloads page, each where Steam shows the same state
 * (steamDownloadsPlaces.ts, steamDownloadsPlacement.ts). Rendered from the route frame, so the rows share its
 * navigation tree; Up/Down follow the drawn order (steamDownloadsNativeNav.ts). Steam keeps the first focus of its
 * page, unless the first thing drawn is a GameDeck transfer under way: then that one, at the entry only.
 */
export const GameDeckDownloadsInline = connectSteamDownloadsRuntime<Props>(InlineBody);
function InlineBody({ pageRef, runtime }: Props & { runtime: Runtime }) {
  const locale = useSteamLocale(), layout = useDownloadsLayout(pageRef), places = downloadPlaces(runtime.feed, steamNewestCompleted()), { hosts } = layout;
  const hero = hosts.hero && !layout.steamHero ? places.now[0] || null : null, now = hero ? places.now.slice(1) : places.now;
  const tail = !!hosts.tail;
  const order: [Transfer, string][] = [...(hero ? [[hero, 'hero']] : []), ...now.map(x => [x, 'now']), ...places.next.map(x => [x, 'next']), ...places.scheduled.map(x => [x, 'scheduled']), ...(hosts.first ? places.first : []).map(x => [x, 'first']), ...(hosts.first ? places.completed : [...places.first, ...places.completed]).map(x => [x, 'completed'])] as [Transfer, string][];
  const rowRefs = React.useRef<(HTMLDivElement | null)[]>([]);
  const { remember, returnId } = useNativeDownloadsReturn(pageRef as any, true);
  const actions = useRowActions(runtime, remember);
  useDownloadsFocusRecovery(pageRef, rowRefs, order.length);
  useNativeDownloadsNavigation(pageRef, order.length);
  // The entry: a transfer under way drawn first (Steam's header, or the top of the list) takes the first focus once.
  const pressed = React.useRef(false), entry = useFocusHandoff(), drawn = React.useRef(layout);
  drawn.current = layout;
  // Read from the page when the hand-off runs: the line drawn first, if it is a GameDeck transfer under way.
  const first = () => pageRef.current?.querySelector<HTMLElement>('[data-gd-place="hero"]')
    || (!drawn.current.steamHero && !drawn.current.hosts.hero && !drawn.current.hosts.tail ? pageRef.current?.querySelector<HTMLElement>('[data-gd-place="now"]') || null : null);
  React.useLayoutEffect(() => {
    const doc = pageRef.current?.ownerDocument;
    if (!returnId) entry(first, () => !pressed.current);
    return doc ? onCapture(doc, ['keydown', 'vgp_onbuttondown', 'pointerdown'], () => { pressed.current = true; }, 'steamDownloadsInline') : undefined;
  }, []);
  const row = ([item, place]: [Transfer, string], index: number) => <DownloadRow key={`${item.kind}-${item.id}`} item={item} runtime={runtime} locale={locale} skin={layout.skin.row} place={place} actions={actions} rowRef={el => { rowRefs.current[index] = el; }}/>;
  const at = (place: string) => order.map((entry, index) => [entry, index] as const).filter(([entry]) => entry[1] === place).map(([entry, index]) => row(entry, index));
  const portal = (host: HTMLElement | null, content: React.ReactNode, show: boolean) => host && show && !tail ? createPortal(content, host) : null;
  return <>
    {!hero && !layout.steamHero && hosts.hero && !tail && createPortal(<DownloadsIdle/>, hosts.hero)}   {/* The empty band says the free space */}
    {hero && hosts.hero && !tail && createPortal(<DownloadsHero item={hero} runtime={runtime} history={runtime.history} actions={actions} rowRef={el => { rowRefs.current[0] = el; }}/>, hosts.hero)}
    {portal(hosts.now, at('now'), now.length > 0)}
    {portal(hosts.next, at('next'), places.next.length > 0)}
    {portal(hosts.scheduled, <>{layout.heading.scheduled && <Heading layout={layout} label={tr('Programmé', 'Scheduled')} count={places.scheduled.length}/>}{at('scheduled')}</>, places.scheduled.length > 0)}
    {portal(hosts.first, at('first'), !!hosts.first && places.first.length > 0)}
    {portal(hosts.completed, <>{layout.heading.completed && <Heading layout={layout} label={tr('Terminé', 'Completed')} count={places.first.length + places.completed.length}/>}{at('completed')}</>, (hosts.first ? places.completed : [...places.first, ...places.completed]).length > 0)}
    {tail && order.length > 0 && createPortal(<section className="gd-dl-tail" data-gamedeck-downloads-panel="1"><Heading layout={layout} label={tr('Catalogue','Catalog')} count={order.length}/>{order.map(row)}</section>, hosts.tail!)}
  </>;
}
