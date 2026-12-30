import type { ScreenCtx } from '../app';
import { DEPENDENCY_ACTIONS_CSS } from '../core/dependencyActionsStyles';
import { systemPackageHint } from '../core/runtime';
import { BusyButton } from '../controllerBusyButton';
import { tr } from '../core/i18n';
import { CxIcon, CxMessage, said } from '../ui/gd';

import { linearRowButton } from '../controllerLinearNav';
import { gx } from '../core/gdLook';
export function renderDependencies(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, DialogButton: GdButton, Focusable, PanelSection, PanelSectionRow, ProgressBar, actionRpc, backendBanner, deps, fullscreen, goBack, header, loadDependencies, msg, setMsg, status } = ctx;
return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        <style>{DEPENDENCY_ACTIONS_CSS}</style>
        {header(tr('Outils de compatibilité','Compatibility tools'))}
        <Focusable data-gd-subview-entry tabIndex={0} role="group" aria-label={tr('État des outils','Tool status')} onActivate={()=>{}} style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.75,padding:'8px 0'}}>{tr('Outils détectés sur cet appareil. Sélectionner une action pour installer, mettre à jour ou réparer un outil.','Tools found on this device. Pick an action to install, update or repair a tool.')}</Focusable>
        {backendBanner}
        <PanelSection title={tr(`${deps.ready||0}/${deps.total||0} disponibles`,`${deps.ready||0}/${deps.total||0} available`)}>
          {deps.loading&&!(deps.items||[]).length&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)'}}>{tr('Détection des dépendances…','Detecting dependencies…')}<ProgressBar nProgress={0} indeterminate /></div></PanelSectionRow>}
          {deps.error&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)',color:gx.error,wordBreak:'break-word'}}><CxIcon tone="error"/> {deps.error}</div></PanelSectionRow>}
          {(deps.errors||[]).length>0&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)',color:gx.warn,wordBreak:'break-word'}}>{tr('Certaines vérifications ont échoué : ','Some checks failed: ')}{(deps.errors||[]).join(' · ')}</div></PanelSectionRow>}
          {!deps.loading&&!deps.error&&!(deps.items||[]).length&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)'}}>{tr('Aucun composant signalé par le service du Catalogue. Vérifier que le service et l’interface du Catalogue sont de la même version.','The Catalog’s service reported no component. Check that the Catalog’s service and interface are the same version.')}</div></PanelSectionRow>}
          {(deps.items||[]).map((d:any)=>{const phase=String(d?.job?.phase||'');const busy=['starting','installing','download','verify','configure','start'].includes(phase);return <PanelSectionRow key={d.id}><div className="gd-dependency-row" style={{width:'100%'}}>
            <b>{d.available?<CxIcon tone="ok"/>:'○'} {d.label}{d.managed?tr(' · géré par le Catalogue',' · managed by the Catalog'):''}</b>
            <div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.68,wordBreak:'break-word'}}>{d.available?tr('Disponible','Available'):tr('Absent','Missing')}{d.version?' · '+d.version:''}{d.required_for?' · '+d.required_for:''}{d.requires_system_package?tr(' · paquet système',' · system package'):''}{d.path?' · '+d.path:''}</div>
            {d.probe_error&&<div style={{fontSize:'var(--gd-fs-meta,13px)',color:gx.error,wordBreak:'break-word'}}>{tr('Vérification : ','Check: ')}{d.probe_error}</div>}
            {busy&&<div style={{fontSize:'var(--gd-fs-meta,13px)',marginTop:4,width:'100%'}}>
              <div><CxIcon tone="busy"/> {(tr({starting:'Préparation',installing:'Installation',download:'Téléchargement',verify:'Vérification',configure:'Configuration',start:'Démarrage'},{starting:'Preparing',installing:'Installing',download:'Downloading',verify:'Verifying',configure:'Configuring',start:'Starting'}) as Record<string,string>)[phase]||tr('Opération en cours','In progress')}{d?.job?.detail?` · ${d.job.detail}`:''}</div>
              <ProgressBar nProgress={Number(d?.job?.progress||0)} indeterminate={d?.job?.progress==null||!Number.isFinite(Number(d?.job?.progress))}/>
              {d?.job?.progress!=null&&Number.isFinite(Number(d?.job?.progress))&&<div style={{opacity:.65,marginTop:2}}>{Math.max(0,Math.min(100,Number(d.job.progress))).toFixed(0)} %</div>}
            </div>}
            {phase==='done'&&<div style={{fontSize:'var(--gd-fs-meta,13px)',color:gx.accent,marginTop:4}}>{tr('Opération terminée','Done')}</div>}
            {phase==='error'&&<div style={{fontSize:'var(--gd-fs-meta,13px)',color:gx.error,marginTop:4,wordBreak:'break-word'}}><CxIcon tone="error"/> {d?.job?.error||tr('Échec','Failed')}</div>}
            {['python3','bubblewrap','xvfb'].includes(d.id)&&d.available&&!d.managed?<div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.7,marginTop:8}}>{tr(`${d.id==='python3'?'Python':d.id==='bubblewrap'?'Bubblewrap':'Xvfb'} système fonctionnel : conservé, aucun ajout nécessaire.`,`System ${d.id==='python3'?'Python':d.id==='bubblewrap'?'Bubblewrap':'Xvfb'} works: kept, nothing to add.`)}</div>:<Focusable className="gd-dependency-actions" flow-children="row" onButtonDown={linearRowButton}>
              {/* Stable keyed slots + BusyButton. Buttons used to unmount while the job ran
                  (!busy&&…) and « Installer » became « Mettre à jour » in another slot: focus was lost. */}
              {d.installable?<>
                <BusyButton key="primary" busy={busy} className="gd-dependency-action" onClick={d.available?async()=>{setMsg(tr(`Mise à jour de ${d.label}…`,`Updating ${d.label}…`));const r=await actionRpc('update_dependency',[d.id],tr(`Mise à jour de ${d.label}`,`Updating ${d.label}`));setMsg(r?.started?said.busy(tr(`Mise à jour de ${d.label} lancée`,`${d.label} update started`)):r?.ok?said.ok(tr(`${d.label} à jour${r.steam_restart_required?' · redémarrer Steam':''}`,`${d.label} up to date${r.steam_restart_required?' · restart Steam':''}`)):said.error(r?.error||tr('Échec','Failed')));await loadDependencies(false);}:async()=>{setMsg(tr(`Installation de ${d.label}…`,`Installing ${d.label}…`));const r=await actionRpc('install_dependency',[d.id],tr(`Installation de ${d.label}`,`Installing ${d.label}`));setMsg(r?.started?said.busy(tr(`Installation de ${d.label} lancée`,`${d.label} install started`)):r?.ok?said.ok(tr(`${d.label} prêt${r.steam_restart_required?' · redémarrer Steam':''}`,`${d.label} ready${r.steam_restart_required?' · restart Steam':''}`)):said.error(r?.error||tr('Échec','Failed')));await loadDependencies(false);}}>{d.available?tr('Mettre à jour','Update'):tr('Installer','Install')}</BusyButton>
                {d.available&&<BusyButton key="repair" busy={busy} className="gd-dependency-action" onClick={async()=>{setMsg(tr(`Réparation de ${d.label}…`,`Repairing ${d.label}…`));const r=await actionRpc('repair_dependency',[d.id],tr(`Réparation de ${d.label}`,`Repairing ${d.label}`));setMsg(r?.started?said.busy(tr(`Réparation de ${d.label} lancée`,`${d.label} repair started`)):r?.ok?said.ok(tr(`${d.label} réparé${r.steam_restart_required?' · redémarrer Steam':''}`,`${d.label} repaired${r.steam_restart_required?' · restart Steam':''}`)):said.error(r?.error||tr('Échec','Failed')));await loadDependencies(false);}}>{tr('Réparer','Repair')}</BusyButton>}
              </>:<GdButton className="gd-dependency-action" key="instructions" onClick={()=>setMsg(d.requires_system_package?systemPackageHint(status?.os||deps?.os,d.label):tr('Installation automatique indisponible','Automatic install unavailable'))}>{tr('Instructions','Instructions')}</GdButton>}
            </Focusable>}
          </div></PanelSectionRow>})}
          <PanelSectionRow><ButtonItem aria-disabled={(!!deps.loading)||undefined} onClick={(event:any)=>{if(!!deps.loading)return;return ((async()=>{await loadDependencies(true);}) as any)(event);}}>{tr('Actualiser les dépendances','Refresh dependencies')}</ButtonItem></PanelSectionRow>
        </PanelSection>
        {msg&&(!String(msg).startsWith('⏳')||(deps.items||[]).some((d:any)=>['starting','installing','download','verify','configure','start'].includes(String(d.job?.phase||''))))&&<CxMessage text={msg}/>}
      </ControllerScreen>
    );
}
