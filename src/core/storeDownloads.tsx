import { useTransferRemovalFocus } from './transferRemovalFocus';
import { useEffect, useRef, useState } from 'react';
import { Focusable } from '@decky/ui';
import { FaGamepad, FaPlay } from 'react-icons/fa';
import { firstControl, useFocusHandoff } from './focusHandoff';
import { focusedIn } from './focusReturn';
import { noteDownloadsEmpty } from './storeSessionState';
import { StoreAction } from './storeAction';
import { notificationImages } from './notificationArtwork';
import { InstallationProgress } from './installationProgress';
import { storeDownloadFacts, storeDownloadsSummary, type StoreTransfer } from './storeDownloadsModel';
import { STORE_DOWNLOADS_CSS } from './storeDownloadsStyles';
import { ShelfHead } from './storeShelf';
import { STOP_TRANSFER } from './transferUx';
import { tr } from './i18n';

function TransferArtwork({ row }: { row: any }) {
  const [failed, setFailed] = useState<string[]>([]);
  const art = row.artwork || {};
  // Landscape header first; keep the original cover available if that header fails.
  const image = notificationImages({ icon: art.header, cover: art.cover, igdb_cover: art.igdb_cover, hero: art.hero }).find(url => !failed.includes(url));
  return <div className="gd-store-download-art" aria-hidden="true">{image ? <img src={image} key={image} alt="" referrerPolicy="no-referrer"
    onError={() => setFailed(previous => previous.includes(image) ? previous : [...previous, image])} /> : <FaGamepad />}</div>;
}

/** The « installed » moments already closed, and the transfers the Catalogue last heard of (published by the app). */
const closedMoments = new Set<string>(), listeners = new Set<() => void>();
let lastFinished: any[] = [], lastPlay: ((row: any) => unknown) | null = null;
const MOMENT_MS = 10 * 60 * 1000;
/** The game a transfer has just installed (in the last ten minutes), if its moment is still open: the end of a transfer says
 * « <game> est installé » with « Jouer », instead of a row that vanishes. Wherever the player was when it ended — the
 * Downloads page, another page of the Catalogue or Steam's library — the moment waits for them in the Catalogue. */
export function installedMoment(_items: StoreTransfer[], finished: any[], now = Date.now()): any | null {
  const done = [...(finished || []), ...announced].filter(row => row?.status === 'installed' && !closedMoments.has(String(row.id))
    && now - Number(row.completed_at || 0) * 1000 < MOMENT_MS);
  return done.sort((a, b) => Number(b.completed_at || 0) - Number(a.completed_at || 0))[0] || null;
}
/** A game installed without a transfer (a direct download the install call finished itself) has its moment too: the page
 * that installed it sends « gamedeck-installed » with the Catalogue entry, when the player left it meanwhile (on it, the sheet
 * itself says « Jouer »). */
const announced: any[] = [];
export const INSTALLED_EVENT = 'gamedeck-installed';
export function announceInstalled(entry: any, now = Date.now()) {
  if (!entry?.id) return;
  const row = { id: `catalog:${entry.id}`, catalog_id: entry.id, title: entry.title, artwork: entry.artwork || {}, status: 'installed', completed_at: now / 1000 };
  closedMoments.delete(row.id);
  announced.splice(0, announced.length, ...announced.filter(old => old.id !== row.id), row);
  for (const listener of listeners) listener();
}
export function closeInstalledMoment(id: string) { closedMoments.add(String(id)); for (const listener of listeners) listener(); }
/** The app hands over each new list of transfers, and how « Jouer » starts a game: the other pages show the moment too. */
export function publishFinishedTransfers(rows: any[], play?: (row: any) => unknown) {
  lastFinished = (rows || []).filter(row => row?.status === 'installed'); if (play) lastPlay = play;
  for (const listener of listeners) listener();
}

/** The moment itself: the game, « Jouer » and « Plus tard », each with the legend of what A does. */
function MomentRow({ moment, play, close, holder }: { moment: any; play: () => void; close: () => void; holder?: any }) {
  const title = String(moment?.title || tr('Le jeu', 'The game'));
  return <Focusable ref={holder} className="gd-store-download-moment" data-gd-installed-moment={moment.id} flow-children="row" role="status">
    <TransferArtwork row={moment} />
    <h3>{tr(`${title} est installé`, `${title} is installed`)}</h3>
    <StoreAction className="gd-primary-install" onOKActionDescription={tr('Jouer','Play')} onClick={play}><FaPlay aria-hidden="true" /> {tr('Jouer','Play')}</StoreAction>
    <StoreAction onOKActionDescription={tr('Plus tard','Later')} onClick={close}>{tr('Plus tard','Later')}</StoreAction>
  </Focusable>;
}

/** On the Catalogue's other pages: the same moment above the page. It never takes the focus: the player is busy there. */
export function InstalledMomentBar() {
  const [, redraw] = useState(0);
  useEffect(() => {
    const listener = () => redraw(n => n + 1), view: any = typeof window !== 'undefined' ? window : null;
    const onInstalled = (event: any) => announceInstalled(event?.detail);
    listeners.add(listener); view?.addEventListener?.(INSTALLED_EVENT, onInstalled);
    return () => { listeners.delete(listener); view?.removeEventListener?.(INSTALLED_EVENT, onInstalled); };
  }, []);
  const moment = installedMoment([], lastFinished), holder = useRef<HTMLDivElement>(null), handoff = useFocusHandoff();
  if (!moment) return null;
  // « Plus tard » removes the control that held the focus: the page below takes it, as ▼ would have
  const later = () => { const bar = holder.current, doc = bar?.ownerDocument, had = !!(doc && bar?.contains(focusedIn(doc)));
    closeInstalledMoment(moment.id); if (had) handoff(() => firstControl(doc?.querySelector('[data-gd-store-page]'))); };
  return <><style>{STORE_DOWNLOADS_CSS}</style><MomentRow holder={holder} moment={moment} close={later}
    play={() => { closeInstalledMoment(moment.id); void lastPlay?.(moment); }} /></>;
}

/** A transfer just started from this page itself (« Depuis un fichier »): the page does not change, its new card takes the focus. */
let started = '';
export function followTransfer(id: string) { started = id; }

export function StoreDownloads({ items, open, cancel, pause, browse, ready=true, finished=[], play }: { ready?:boolean; items: StoreTransfer[]; open: (item: StoreTransfer) => void; cancel: (item: StoreTransfer) => boolean | Promise<boolean>; /** Y: paused, or going on again */ pause?: (item: StoreTransfer) => unknown; browse: () => void; finished?: any[]; play?: (row: any) => unknown }) {
  const {rootRef,afterRemoval}=useTransferRemovalFocus();
  const cancelTransfer=async(item:StoreTransfer)=>{try{if(await cancel(item)===true)afterRemoval(item.key);}catch{/* The parent action reports failure; do not request a focus transfer. */}};
  const [, redraw] = useState(0);
  const moment = installedMoment(items, finished), momentRef = useRef<HTMLDivElement>(null), handoff = useFocusHandoff();
  // An install started from this page by « Depuis un fichier »: its card takes the focus from that button when it is drawn
  const own = useRef(''), onOpener = () => { const doc = rootRef.current?.ownerDocument; return !!doc && !!focusedIn(doc)?.closest?.('[data-gd-local-file-install]'); };
  useEffect(() => {
    if (!started) return;
    own.current = started; started = ''; handoff(() => rootRef.current?.querySelector<HTMLElement>(`[data-gd-download-id="${own.current}"]`) || null, onOpener);
  });
  // The row that held the focus is gone with its transfer: « Jouer » takes it — never while the player is elsewhere
  useEffect(() => {
    if (!moment) return;
    const doc = rootRef.current?.ownerDocument, now = doc ? focusedIn(doc) : null, mine = own.current === String(moment.id) && onOpener();
    if (mine || !now || now === doc?.body || rootRef.current?.contains(now)) {
      handoff(() => firstControl(momentRef.current));
      // Steam may not know a button drawn this instant: the hand-off tries again at the next drawing, which may be seconds away
      const again = [200, 500, 1000].map(ms => setTimeout(() => redraw(n => n + 1), ms));
      return () => again.forEach(clearTimeout);
    }
  }, [moment?.id]);
  const closeMoment = () => { if (!moment) return; closeInstalledMoment(moment.id); redraw(n => n + 1); handoff(() => firstControl(rootRef.current?.querySelector('[data-gd-download-id], [data-gd-download-empty-action]'))); };
  if (ready) noteDownloadsEmpty(!items.length && !moment);
  const summary = storeDownloadsSummary(items), word = (n: number, fr: string, en: string) => (n ? `${n} ${tr(fr, en)}` : '');
  const counted = [[word(summary.active - summary.paused, 'en cours', 'active'), word(summary.paused, 'en pause', 'paused'), word(summary.ready, 'à terminer', 'to finish'), word(summary.error, 'à vérifier', 'to check')].filter(Boolean).join(', '), summary.moving ? summary.speed : ''].filter(Boolean).join(' · ');
  return <section ref={rootRef} data-gd-store-downloads data-gd-downloads-ready={ready} aria-label={tr('Transferts du Catalogue','Catalog transfers')}>
    <style>{STORE_DOWNLOADS_CSS}</style>
    <ShelfHead title={tr('Téléchargements','Downloads')} note={items.length ? counted : undefined} />
    {moment && <MomentRow holder={momentRef} moment={moment} close={closeMoment} play={() => { closeInstalledMoment(moment.id); redraw(n => n + 1); void play?.(moment); }} />}
    {!items.length && !ready ? <div role="status" aria-live="polite">{tr('Chargement des transferts…','Loading transfers…')}</div> : !items.length ? <div className="gd-store-download-empty"><p>{tr('Aucun téléchargement en cours.','No download in progress.')}</p><StoreAction data-gd-download-empty-action onClick={browse}>{tr('Parcourir le Catalogue','Browse the Catalog')}</StoreAction></div>
      : <Focusable className="gd-store-download-list" flow-children="column" aria-label={tr('Liste des transferts','Transfer list')}>{items.map(item => {
        const facts = storeDownloadFacts(item), words = item.state === 'ready' ? tr('Continuer','Continue') : item.state === 'error' ? tr('Vérifier','Check') : tr('Gérer','Manage');
        // X stops it for good (asked first); Y pauses it or lets it go on, from both buttons of the card
        const paused = item.row.status === 'paused', pausable = !!pause && item.kind === 'job' && ['downloading', 'queued', 'paused'].includes(String(item.row.status || ''));
        const stops = { onSecondaryButton: () => void cancelTransfer(item), onSecondaryActionDescription: STOP_TRANSFER }, holds = pausable ? { onOptionsButton: () => void pause!(item), onOptionsActionDescription: paused ? tr('Reprendre','Resume') : 'Pause' } : {};
        return <Focusable key={item.key} className="gd-store-download-card" flow-children="row" data-gd-download-key={item.key}>
          <TransferArtwork row={item.row} />
          <div className="gd-store-download-content"><h3>{facts.title}</h3>
            <div className="gd-store-download-summary"><b data-state={paused ? 'paused' : item.state}>{item.state === 'ready' ? tr('Installation à terminer','Install to finish') : item.state === 'error' ? tr('À vérifier','To check') : item.row.status === 'installing' || item.row.type === 'local' ? tr('Installation','Installing') : paused ? tr('En pause','Paused') : facts.waits ? facts.waits : item.row.update_mode ? tr('Mise à jour','Update') : tr('Téléchargement','Downloading')}</b>{facts.line}</div>
            {facts.showProgress && (facts.indeterminate ? <InstallationProgress row={{ ...item.row, install_progress_indeterminate: true }} value={0} />
              : <div className="gd-store-download-bar" data-state={paused ? 'paused' : item.state} role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(facts.progress)}><i style={{ width: `${facts.progress}%` }} /></div>)}
            {facts.message && <div className="gd-store-download-message">{facts.message}</div>}
            {facts.error && <div className="gd-store-download-error">{facts.error}</div>}
          </div>
          <Focusable className="gd-store-download-actions" flow-children="row">
            <StoreAction className="gd-store-download-action" data-gd-download-id={item.row.id} aria-label={`${facts.title} · ${facts.action}`} onClick={() => open(item)} onOKActionDescription={words} {...stops} {...holds}>{words}</StoreAction>
            <StoreAction kind="danger" className="gd-store-download-action gd-store-download-cancel" aria-label={`${facts.title} · ${STOP_TRANSFER}`} onClick={() => void cancelTransfer(item)} onOKActionDescription={STOP_TRANSFER} {...holds}>{tr('Arrêter','Stop')}</StoreAction>
          </Focusable>
        </Focusable>;
      })}</Focusable>}
  </section>;
}
