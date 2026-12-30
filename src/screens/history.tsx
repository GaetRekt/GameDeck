import {StoreFilterControl,StoreFilterStyles} from '../core/storeFilterControl';
import {eventLabel,providerLabel} from '../core/sourceLabel';
import type { ScreenCtx } from '../app';
import {localDateTime} from '../core/steamLanguage';
import {historyMark} from '../core/historyStatus';
import { FaBan, FaCheckCircle, FaClock, FaTimes } from 'react-icons/fa';
import { linearRowButton } from '../controllerLinearNav';
import { tr } from '../core/i18n';
import { CxMessage, cx, said } from '../ui/gd';
/** The state of an event is the charter's icon in its token colour, with its words for a screen reader. */
const HISTORY_ICON = { done: [FaCheckCircle, cx.ok, 'Réussi', 'Succeeded'], waiting: [FaClock, cx.dim, 'En attente', 'Waiting'], stopped: [FaBan, cx.dim, 'Annulé', 'Cancelled'], failed: [FaTimes, cx.error, 'Échec', 'Failed'] } as const;
function historyIcon(status: unknown) { const state = historyMark(status); if (!state) return null; const [Icon, color, fr, en] = HISTORY_ICON[state]; return <Icon role="img" aria-label={tr(fr, en)} style={{ color, marginRight: 8, verticalAlign: '-0.1em' }} />; }
import { confirmDestructive } from '../core/destructiveConfirm';
import { gx } from '../core/gdLook';
/**
 * Read with a controller. Until then no event was a stop for the focus: from « Appliquer / actualiser » one
 * press went to « Précédent », eighty events lower, and the middle of the page never came on screen. Each event is now a stop, a page is half as long, and in full screen L2 / R2 turn the pages.
 * A stop is keyed by its place in the page, not by its event: keyed by event, turning the page unmounted the stop
 * that held the focus and left the focus nowhere until the next press.
 */
const ROW_STYLE=`[data-gd-history-row]{width:100%;padding:6px 8px;border-radius:8px;box-sizing:border-box}[data-gd-history-row].gpfocus{background:color-mix(in srgb,${gx.text} 10%,transparent);box-shadow:inset 0 0 0 3px ${gx.accent};outline:none}`;
export const historyPageSize=(fullscreen:boolean)=>fullscreen?40:20;
export const historyPages=(rows:number,fullscreen:boolean)=>Math.max(1,Math.ceil(Math.max(0,rows)/historyPageSize(fullscreen)));
export const historyTurn=(page:number,dir:number,pages:number)=>Math.max(0,Math.min(pages-1,page+(dir<0?-1:1)));
const HISTORY_TYPES=['all','install','update','update-rollback','repair','move','uninstall','download','torrent','dependency','dependency-update','dependency-repair','provider-install','provider-rollback','provider-uninstall'];
export function renderHistory(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, DialogButton: GdButton, FaSync, Focusable, PanelSection, PanelSectionRow, actionRpc, fullscreen, goBack, header, historyEvent, historyPage, historyRows, historyStatus, loadHistory, msg, setHistoryEvent, setHistoryPage, setHistoryRows, setHistoryStatus, setMsg } = ctx;
  const per=historyPageSize(!!fullscreen),pages=historyPages(historyRows.length,!!fullscreen),page=Math.min(historyPage,pages-1),turn=(dir:number)=>setHistoryPage(historyTurn(page,dir,pages));
return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen} onTrigger={pages>1?turn:undefined} triggerHint={`Page ${page+1}/${pages}`}>
        {header(tr('Historique du Catalogue','Catalog history'))}
        <style>{ROW_STYLE}</style>
        <PanelSection title={tr('Filtres','Filters')}>
          {/* A press opens the choices (fifteen types: fourteen presses were needed to come back to the first). */}
          <PanelSectionRow><StoreFilterStyles/><StoreFilterControl label="Type" value={historyEvent} options={HISTORY_TYPES.map(id=>({data:id,label:id==='all'?tr('Tous','All'):eventLabel(id)}))} onChange={setHistoryEvent}/></PanelSectionRow>
          <PanelSectionRow><StoreFilterControl label={tr('Statut','Status')} value={historyStatus} options={[{data:'all',label:tr('Tous','All')},{data:'ok',label:tr('Réussi','Succeeded')},{data:'queued',label:tr('En file','Queued')},{data:'error',label:tr('Erreur','Error')}]} onChange={setHistoryStatus}/></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" onClick={loadHistory}><FaSync/> {tr('Appliquer / actualiser','Apply / refresh')}</ButtonItem></PanelSectionRow>
        </PanelSection>
        <PanelSection title={tr(`${historyRows.length} ${historyRows.length>1?'événements':'événement'}${pages>1?` · page ${page+1}/${pages}`:''}`,`${historyRows.length} ${historyRows.length>1?'events':'event'}${pages>1?` · page ${page+1}/${pages}`:''}`)}>
          {historyRows.slice(page*per,(page+1)*per).map((x:any,slot:number)=><PanelSectionRow key={'slot-'+slot}><Focusable data-gd-history-row tabIndex={0} role="group" aria-label={`${x.title||x.event} · ${eventLabel(x.event)}`} onActivate={()=>{}}>
            <b>{historyIcon(x.status)}{x.title||x.event}</b>
            <div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.65}}>{localDateTime(x.ts)} · {eventLabel(x.event)}{x.provider?` · ${providerLabel(x.provider,ctx.providers)}`:''}</div>
            {x.detail&&<div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.72,wordBreak:'break-word'}}>{x.detail}</div>}
          </Focusable></PanelSectionRow>)}
          {pages>1&&<PanelSectionRow><Focusable flow-children="row" navEntryPreferPosition={4 as any} style={{display:'flex',gap:8,width:'100%'}} onButtonDown={linearRowButton}><GdButton aria-disabled={page<=0||undefined} preferredFocus={page>0&&page+1>=pages} style={page<=0?{opacity:.45}:undefined} onClick={()=>{if(page>0)turn(-1);}}>{tr('Précédent','Previous')}</GdButton><div style={{padding:'8px',fontSize:'var(--gd-fs-meta,13px)'}}>Page {page+1}/{pages}</div><GdButton aria-disabled={page+1>=pages||undefined} preferredFocus={page+1<pages} style={page+1>=pages?{opacity:.45}:undefined} onClick={()=>{if(page+1<pages)turn(1);}}>{tr('Suivant','Next')}</GdButton></Focusable></PanelSectionRow>}
          <PanelSectionRow><ButtonItem layout="below" onClick={async()=>{if(!await confirmDestructive(tr('Effacer l’historique','Clear the history'),tr('Supprimer tout l’historique du Catalogue ? Cette action n’efface pas les jeux ni les fichiers.','Delete the whole Catalog history? Games and files are not touched.'),tr('Effacer','Clear')))return;const r=await actionRpc('clear_history',[],tr('Effacement de l’historique','Clearing the history'));if(!r?.ok){if(!r?.rpc_error)setMsg(said.error(r?.error||tr('Échec','Failed')));return;}setHistoryRows([]);setMsg(said.ok(tr('Historique effacé','History cleared')));}}>{tr('Effacer l’historique','Clear the history')}</ButtonItem></PanelSectionRow>
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
}
