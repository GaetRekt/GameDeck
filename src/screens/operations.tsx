import {eventLabel,PANEL_ROW_BUTTON} from '../core/sourceLabel';
import type { ScreenCtx } from '../app';
import { linearRowButton } from '../controllerLinearNav';
import { KEEP_TRANSFER, STOP_TRANSFER, TRANSFER_CANCEL_CONFIRM } from '../core/transferUx';
import { InstallationProgress, formatPercent } from '../core/installationProgress';
import { tr } from '../core/i18n';
import { said } from '../ui/gd';
import { focusTransferRow } from '../core/storeEntryFocus';
import { confirmDestructive } from '../core/destructiveConfirm';
/** The line says the step, the measure and the time left — the method goes under it;
 * a stop says what it throws away, and its two buttons never share a word (« Annuler » was both « keep » and « stop »). */
const UNPACK_DETAIL=/^(?:Décompression|Unpacking)\s*·\s*\d+(?:[.,]\d+)?\s*%$/;
export function operationPace(x:any,st:(s:any)=>string,shortDuration:(n:number)=>string):string{
  const pct=Number(x?.progress),eta=Number(x?.eta_seconds)||0;
  const step=x?.stage==='extract'?tr('Décompression','Unpacking'):st(x?.status);
  return [step,!x?.indeterminate&&Number.isFinite(pct)&&x?.progress!=null?formatPercent(pct):'',eta>0?tr(`reste ~${shortDuration(eta)}`,`~${shortDuration(eta)} left`):''].filter(Boolean).join(' · ');
}
export function stopConfirmText(x:any,bytes:(n:number)=>string):string{
  const done=Number(x?.bytes_done)||0;
  return done>0?tr(`${x.title} · ${bytes(done)} téléchargés seront supprimés. Un téléchargement arrêté devra être relancé.`,`${x.title} · ${bytes(done)} downloaded will be deleted. A stopped download will have to be started again.`):`${x.title} · ${TRANSFER_CANCEL_CONFIRM}`;
}
export function renderOperations(ctx: ScreenCtx): any {
  const { ControllerScreen, DialogButton: GdButton, Focusable, PanelSection, PanelSectionRow, actionRpc, bytes, controllerState, fullscreen, goBack, header, operations, setMsg, setOperations, setView, shortDuration, st } = ctx;
  const keep=KEEP_TRANSFER,stop=STOP_TRANSFER;
return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Centre d’opérations','Operations center'))}
        <PanelSection title={tr(`${operations.count||0} ${(operations.count||0)>1?'opérations':'opération'}${controllerState?.game_active?' · jeu en cours':''}`,`${operations.count||0} ${(operations.count||0)>1?'operations':'operation'}${controllerState?.game_active?' · game running':''}`)}>
          {!(operations.items||[]).length&&<PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.7}}>{tr('Aucune opération à suivre.','No operation to follow.')}</div></PanelSectionRow>}
          {(operations.items||[]).map((x:any)=>{
            const reload=async()=>setOperations((await actionRpc('get_operation_center',[],tr('Centre d’opérations','Operations center')))||{items:[]});
            const canToggle=['torrent','direct'].includes(x.kind)&&(x.can_pause||x.can_resume);
            const toggle=async()=>{const resume=!x.can_pause&&x.can_resume;const r=await actionRpc(resume?'resume_torrent_job':'pause_torrent_job',[x.id.replace(/^(torrent|direct):/,'')],resume?tr('Reprise','Resuming'):tr('Pause','Pausing'));if(r?.ok)await reload();};
            const cancel=x.can_cancel&&['torrent','direct','move','download'].includes(x.kind)?async()=>{
              if(x.kind==='move'){if(!await confirmDestructive(tr('Annuler le déplacement','Cancel the move'),tr(`Arrêter la copie de ${x.title} ? La copie partielle est supprimée, le jeu reste à son emplacement actuel.`,`Stop copying ${x.title}? The partial copy is deleted; the game stays where it is.`),tr('Arrêter la copie','Stop the copy'),tr('Continuer la copie','Keep copying')))return;const r=await actionRpc('cancel_move',[x.id],tr('Annulation du déplacement','Cancelling the move'));setMsg(r?.ok?tr('Annulation du déplacement demandée','Move cancellation requested'):said.error(r?.error||tr('Échec','Failed')));await reload();return;}
              if(x.kind==='download'){if(!await confirmDestructive(tr('Arrêter le téléchargement','Stop the download'),stopConfirmText(x,bytes),stop,keep))return;const r=await actionRpc('cancel_download',[x.id.replace(/^download:/,'')],tr('Annulation du téléchargement','Cancelling the download'));if(r?.ok)await reload();return;}
              if(!await confirmDestructive(tr('Arrêter le transfert','Stop the transfer'),stopConfirmText(x,bytes),stop,keep))return;const jid=String(x.id||'').replace(/^(torrent|direct):/,'');const r=await actionRpc('cancel_torrent_job',[jid,true],x.kind==='direct'?tr('Annulation du téléchargement direct','Cancelling the direct download'):tr('Annulation du téléchargement','Cancelling the download'));if(r?.ok)await reload();
            }:null;
            const seeable=['torrent','direct','download'].includes(x.kind);
            const see=()=>{focusTransferRow(String(x.id||'').replace(/^(torrent|direct|download):/,''));setView('downloads');};
            const detail=[eventLabel(x.kind),UNPACK_DETAIL.test(String(x.detail||'').trim())?'':x.detail].filter(Boolean).join(' · ');
            // Steam footer legends — X cancels, Y pauses/resumes from any button of the row.
            const legend:any={...(cancel?{onSecondaryButton:()=>void cancel(),onSecondaryActionDescription:x.kind==='move'?tr('Arrêter la copie','Stop the copy'):stop}:{}),
              ...(canToggle?{onOptionsButton:()=>void toggle(),onOptionsActionDescription:!x.can_pause&&x.can_resume?tr('Reprendre','Resume'):'Pause'}:{})};
            return <PanelSectionRow key={x.id}><div style={{width:'100%'}}>
            <b>{x.title}</b><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.8,fontVariantNumeric:'tabular-nums'}}>{operationPace(x,st,shortDuration)}</div>
            {detail&&<div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.6,overflowWrap:'break-word'}}>{detail}</div>}
            {(x.indeterminate||Number.isFinite(Number(x.progress)))&&<InstallationProgress row={{status:'installing',install_progress:x.progress,install_progress_indeterminate:!!x.indeterminate}} value={Number(x.progress)||0}/>}
            {/* « Voir » first, on a line of its own, so that the focus never opens on a stop; X does not stop from it. */}
            {seeable&&<Focusable style={{marginTop:6,width:'100%'}}><GdButton key="see" style={{width:'100%',minWidth:0}} onClick={see}>{tr('Voir','See')}</GdButton></Focusable>}
            <Focusable {...legend} flow-children="row" onButtonDown={linearRowButton} style={{display:'flex',gap:8,marginTop:6,width:'100%'}}>
              {/* One keyed Pause ⇄ Reprendre node, so the focused button survives the flip. */}
              {canToggle&&<GdButton key="pause-resume" style={PANEL_ROW_BUTTON} onClick={()=>void toggle()}>{!x.can_pause&&x.can_resume?tr('Reprendre','Resume'):'Pause'}</GdButton>}
              {cancel&&<GdButton key="cancel" style={PANEL_ROW_BUTTON} onClick={()=>void cancel()}>{tr('Arrêter','Stop')}</GdButton>}
            </Focusable>
          </div></PanelSectionRow>;})}
        </PanelSection>
      </ControllerScreen>
    );
}
