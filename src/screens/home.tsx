import type { ScreenCtx } from '../app';
import { useState } from 'react';
import { HomeReturnFocus } from '../core/settingsReturnFocus';
import { openFullscreenStore } from '../core/storeNavigation';
import { tr } from '../core/i18n'; import { libraryCount } from '../core/filesGone';
import { gdFont } from '../ui/gd';
import { CxQamPanel } from '../ui/console';
import { FaStore } from 'react-icons/fa';
import { installationPercent } from '../core/installationProgress';
import { transferIndeterminate } from '../core/transferProgressState';

// The panel shows what serves in passing — the Store, the library, the downloads, the settings. The other entries
// are one press away under « Plus » (thirteen entries, three of them catalogues).
// « Plus » keeps only what the Store has not — the catalogues are in the Store, the
// advanced library is « Bibliothèque », the Steam catalogue is in Settings.
const MORE = new Set(['operations', 'history', 'sources']);
const ACTIVE = ['installing', 'downloading', 'queued', 'verifying'];
/** « Black Ops 4 · Décompression 86 % »: the transfer under way, as the operations centre says it. */
function activityLine(job: any): string {
  const step = job.status === 'installing' ? (job.install_stage === 'extract' ? tr('Décompression','Unpacking') : tr('Installation','Install')) : job.status === 'downloading' ? tr('Téléchargement','Download') : tr('En attente','Waiting');
  const pct = installationPercent(job, Number(job.status === 'installing' ? job.install_progress : job.progress) || 0);
  return `${job.display_title || job.title || tr('Transfert','Transfer')} · ${step}${transferIndeterminate(job) ? '' : ' ' + pct}`;
}
let moreOpen = false;
const wrap = (fullscreen: boolean, node: any) => fullscreen ? <CxQamPanel>{node}</CxQamPanel> : node;  // For the session: coming back from one of these entries finds them where they were.

function HomeMore({ ButtonItem, PanelSection, PanelSectionRow, from, children }: any) {
  const [open, setOpen] = useState(moreOpen || MORE.has(String(from)));
  return (
    <PanelSection title={tr('Plus','More')}>
      <PanelSectionRow>
        <ButtonItem layout="below" data-gd-home-more aria-expanded={open} description={open ? undefined : tr('Opérations, historique, sources','Operations, history, sources')}
          onClick={() => { moreOpen = !open; setOpen(!open); }}>{open ? tr('Moins d’entrées ▴','Fewer entries ▴') : tr('Plus d’entrées ▾','More entries ▾')}</ButtonItem>
      </PanelSectionRow>
      {open && children}
    </PanelSection>
  );
}

export function renderHome(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, FaBook, FaCog, FaDownload, FaPlug, FaSearch, PanelSection, PanelSectionRow, SearchResult, StoreOffer, bridgeVersion, downloads, fullscreen, goBack, library, nativeBridgeSnapshot, operations, providers, setView, torrentJobs, view } = ctx;
  const running = torrentJobs.find((x: any) => ACTIVE.includes(String(x.status || '')) && (x.status !== 'queued' || x.install_stage));
  return (
    // Full screen, the same look as in the panel — sections in sentence case, the line under a
    // button at the charter's 16 px (CxQamPanel; the panel itself is drawn in one by index.tsx)
    <HomeReturnFocus from={ctx.lastBackView} enabled={!ctx.storeMode}>{wrap(fullscreen, <ControllerScreen onBack={view !== 'home' ? goBack : undefined} fullscreen={fullscreen}>
      {/* No title: the panel's own says « Catalogue » above (core/qamTitle). */}
      {(nativeBridgeSnapshot.store||nativeBridgeSnapshot.rows.length>0)&&<PanelSection title={tr('Depuis la page Steam','From the Steam page')}>
        {nativeBridgeSnapshot.store&&<PanelSectionRow><StoreOffer key={`store-${nativeBridgeSnapshot.store.appId}-${bridgeVersion}`} initial={nativeBridgeSnapshot.store.game} appId={nativeBridgeSnapshot.store.appId}/></PanelSectionRow>}
        {nativeBridgeSnapshot.rows.length>0&&<PanelSectionRow><div style={{fontSize:gdFont.meta,opacity:.65}}>{tr(<>Recherche Steam « {nativeBridgeSnapshot.query} »</>,<>Steam search “{nativeBridgeSnapshot.query}”</>)}</div></PanelSectionRow>}
        {nativeBridgeSnapshot.rows.slice(0,5).map((r:any)=><PanelSectionRow key={`sr-${r.id}`}><SearchResult row={r}/></PanelSectionRow>)}
      </PanelSection>}
      <PanelSection>
        <PanelSectionRow><ButtonItem layout="below" description={tr('Sélection, Tous les jeux, Téléchargements et Clients tiers, en plein écran.','Selection, All games, Downloads and Community clients, full screen.')} onClick={() => openFullscreenStore(() => setView('catalog-discovery'))}><FaStore /> {tr('Ouvrir le Catalogue','Open the Catalog')}</ButtonItem></PanelSectionRow>
      </PanelSection>
      <PanelSection title={tr('Jouer','Play')}>
        <PanelSectionRow>
          {/* The place this opens, « Jeux installés » — « Bibliothèque » is Steam's own */}
          <ButtonItem layout="below" description={libraryCount(library)} data-gd-home-open="library" onClick={() => setView('library')}>
            <FaBook /> {tr('Jeux installés','Installed games')}
          </ButtonItem>
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" description={tr('Recherche directe dans les sources','Search your sources directly')} data-gd-home-open="search" onClick={() => setView('search')}>
            <FaSearch /> {tr('Rechercher','Search')}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
      <PanelSection title={tr('Activité','Activity')}>
        {running && <PanelSectionRow><ButtonItem layout="below" description={activityLine(running)} data-gd-home-open="operations" onClick={() => setView('operations')}>{tr('Centre d’opérations','Operations center')}</ButtonItem></PanelSectionRow>}
        <PanelSectionRow>
          <ButtonItem layout="below"
            description={`${downloads.length + torrentJobs.filter((x: any) => !['installed', 'cancelled'].includes(x.status)).length} ${(downloads.length + torrentJobs.filter((x: any) => !['installed', 'cancelled'].includes(x.status)).length)>1?tr('transferts','transfers'):tr('transfert','transfer')}`}
            data-gd-home-open="downloads" onClick={() => setView('downloads')}
          >
            <FaDownload /> {tr('Téléchargements','Downloads')}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
      <PanelSection title={tr('Paramètres','Settings')}>
        <PanelSectionRow>
          <ButtonItem layout="below" data-gd-home-open="settings" onClick={() => setView('settings')}>
            {tr(<><FaCog /> Paramètres</>,<><FaCog /> Settings</>)}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
      <HomeMore ButtonItem={ButtonItem} PanelSection={PanelSection} PanelSectionRow={PanelSectionRow} from={ctx.lastBackView}>
        {!running && <PanelSectionRow><ButtonItem layout="below" description={operations.count?tr(`${operations.count} opération${operations.count>1?'s':''} à suivre`,`${operations.count} operation${operations.count>1?'s':''} to follow`):tr('Aucune opération à suivre','No operations to follow')} data-gd-home-open="operations" onClick={()=>setView('operations')}>{tr('Centre d’opérations','Operations center')}</ButtonItem></PanelSectionRow>}
        <PanelSectionRow><ButtonItem layout="below" description={tr('Installations, téléchargements, mises à jour, réparations, déplacements et erreurs','Installs, downloads, updates, repairs, moves and errors')} data-gd-home-open="history" onClick={()=>setView('history')}>{tr('Historique global','Full history')}</ButtonItem></PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" description={`${providers.length} ${providers.length>1?'sources':'source'}`} data-gd-home-open="sources" onClick={() => setView('sources')}>
            <FaPlug /> Sources
          </ButtonItem>
        </PanelSectionRow>
      </HomeMore>
    </ControllerScreen>)}</HomeReturnFocus>
  );
}
