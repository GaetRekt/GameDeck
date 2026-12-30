import type { ScreenCtx } from '../app';
import { systemPackageHint } from '../core/runtime';
import { tr } from '../core/i18n';
import { CxIcon, CxMessage, said } from '../ui/gd';

export function renderOnboarding(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, PanelSection, PanelSectionRow, actionRpc, bytes, deps, fullscreen, goBack, header, msg, persistSetting, pickFolder, providers, refresh, replaceView, saveInstallRoot, setDeps, setMsg, setSmoke, setView, setWizardStep, status, storage, wizardStep } = ctx;

    const steps=tr(['Bienvenue','Stockage','Outils de compatibilité','Sources','Validation'],['Welcome','Storage','Compatibility tools','Sources','Check']);
    const selectedStorage=storage.find((x:any)=>x.selected&&!x.error) || storage.find((x:any)=>!x.error);
    return (
      // Keyed by step — each step remounts with autoFocus on its first control instead of
      // leaving the controller on a node that no longer exists.
      <ControllerScreen key={`wizard-${wizardStep}`} onBack={wizardStep>0?()=>setWizardStep(Math.max(0,wizardStep-1)):()=>{void persistSetting({controller_wizard_completed:true});goBack();}} fullscreen={fullscreen}>
        {header(tr('Configuration du Catalogue','Catalog setup'))}
        <PanelSection title={tr(`Étape ${wizardStep+1}/${steps.length} · ${steps[wizardStep]}`,`Step ${wizardStep+1}/${steps.length} · ${steps[wizardStep]}`)}>
          {wizardStep===0&&<>
            <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',lineHeight:1.5}}>{tr('Cet assistant prépare le Catalogue pour une utilisation salon : stockage, dépendances, premières sources et diagnostic. Tout reste modifiable ensuite dans Paramètres. B : plus tard (l’assistant reste dans Paramètres).','This assistant gets the Catalog ready for the living room: storage, dependencies, first sources and a check-up. Everything can be changed later in Settings. B: later (the assistant stays in Settings).')}</div></PanelSectionRow>
            <PanelSectionRow><ButtonItem onClick={()=>setWizardStep(1)}>{tr('Commencer','Start')}</ButtonItem></PanelSectionRow>
          </>}
          {wizardStep===1&&<>
            {storage.filter((x:any)=>!x.error).map((x:any)=><PanelSectionRow key={x.path}><ButtonItem layout="below" description={tr(`${bytes(x.free)} libres / ${bytes(x.total)}${x.recommended?' · recommandé':''}${x.warning?' · '+x.warning:''}`,`${bytes(x.free)} free / ${bytes(x.total)}${x.recommended?' · recommended':''}${x.warning?' · '+x.warning:''}`)} onClick={async()=>{await saveInstallRoot(x.path,tr('Stockage sélectionné','Storage selected'));}}>{x.selected?<><CxIcon tone="ok"/> </>:x.recommended?'★ ':''}{x.label||x.path}</ButtonItem></PanelSectionRow>)}
            <PanelSectionRow><ButtonItem onClick={async()=>{const v=await pickFolder(selectedStorage?.path||status?.home||'/');if(v)await saveInstallRoot(v,tr('Dossier sélectionné','Folder selected'));}}>{tr('Choisir un autre dossier…','Choose another folder…')}</ButtonItem></PanelSectionRow>
            <PanelSectionRow><ButtonItem onClick={()=>setWizardStep(2)}>{tr('Continuer','Continue')}</ButtonItem></PanelSectionRow>
          </>}
          {wizardStep===2&&<>
            <PanelSectionRow><ButtonItem layout="below" description={tr('Installe uniquement les composants que le Catalogue sait gérer sans modifier la base système','Only installs the components the Catalog can manage without changing the base system')} onClick={async()=>{const todo=(deps.items||[]).filter((d:any)=>!d.available&&d.installable&&!d.requires_system_package);if(!todo.length){setMsg(said.ok(tr('Aucun composant du Catalogue géré ne manque','No Catalog-managed component is missing')));return;}setMsg(tr(`Préparation automatique · ${todo.length} ${todo.length>1?'composants':'composant'}…`,`Automatic setup · ${todo.length} ${todo.length>1?'components':'component'}…`));let ok=0;for(const d of todo){const r=await actionRpc('install_dependency',[d.id],tr(`Installation de ${d.label}`,`Installing ${d.label}`));if(r?.ok||r?.started)ok++;}const next=(await actionRpc('get_dependency_status',[],tr('État des outils','Tools status')))||{items:[]};setDeps(next);setMsg(ok===todo.length?said.ok(tr(`Préparation automatique lancée pour ${ok} ${ok>1?'composants':'composant'}`,`Automatic setup started for ${ok} ${ok>1?'components':'component'}`)):said.warn(tr(`${ok}/${todo.length} ${todo.length>1?'composants préparés':'composant préparé'}`,`${ok}/${todo.length} ${todo.length>1?'components set up':'component set up'}`)));}}>{tr('Préparer automatiquement le Catalogue','Set up the Catalog automatically')}</ButtonItem></PanelSectionRow>
            {(deps.items||[]).map((d:any)=><PanelSectionRow key={d.id}><ButtonItem layout="below" description={`${d.available?tr('Disponible','Available'):tr('Absent','Missing')}${d.version?' · '+d.version:''}${d.requires_system_package?tr(' · composant système',' · system component'):''}`} onClick={async()=>{if(d.available||!d.installable){setMsg(d.available?said.ok(tr('Déjà disponible','Already available')):systemPackageHint(status?.os||deps?.os,d.label));return;}setMsg(tr(`Installation de ${d.label}…`,`Installing ${d.label}…`));const r=await actionRpc('install_dependency',[d.id],tr(`Installation de ${d.label}`,`Installing ${d.label}`));setMsg(r?.started?said.warn(tr(`Installation de ${d.label} lancée`,`${d.label} install started`)):r?.ok?said.ok(tr(`${d.label} prêt`,`${d.label} ready`)):said.error(r?.error||tr('Échec','Failed')));setDeps((await actionRpc('get_dependency_status',[],tr('État des outils','Tools status')))||{items:[]});}}>{d.available?<CxIcon tone="ok"/>:'○'} {d.label}{!d.available&&d.installable?tr(' · Installer',' · Install'):''}</ButtonItem></PanelSectionRow>)}
            <PanelSectionRow><ButtonItem onClick={()=>setWizardStep(3)}>{tr('Continuer','Continue')}</ButtonItem></PanelSectionRow>
          </>}
          {wizardStep===3&&<>
            <PanelSectionRow><ButtonItem layout="below" description={tr('Catalogue Flatpak public · aucune clé','Public Flatpak catalog · no key')} onClick={async()=>{if(providers.some((x:any)=>x.id==='flathub'))return setMsg(said.ok(tr('Flathub déjà configuré','Flathub already set up')));const r=await actionRpc('validate_and_add_source_config',[{id:'flathub',name:'Flathub',type:'flathub',remote:'flathub'}],tr('Ajout de Flathub','Adding Flathub'),25000);setMsg(r?.ok?said.ok(tr('Flathub testé et ajouté','Flathub tested and added')):said.error(r?.error||tr('Échec','Failed')));if(r?.ok)await refresh();}}>{tr('Ajouter Flathub','Add Flathub')}</ButtonItem></PanelSectionRow>
            <PanelSectionRow><ButtonItem layout="below" description={tr('Jeux déjà présents sur un SSD/NAS monté','Games already on a mounted SSD/NAS')} onClick={async()=>{const v=await pickFolder(selectedStorage?.path||status?.home||'/');if(!v)return;const id='local-'+Date.now().toString(36);const r=await actionRpc('validate_and_add_source_config',[{id,name:'Dossier local',type:'localfolder',path:v}],tr('Ajout d’une source locale','Adding a local source'),25000);setMsg(r?.ok?said.ok(tr('Source locale testée et ajoutée','Local source tested and added')):said.error(r?.error||tr('Échec','Failed')));if(r?.ok)await refresh();}}>{tr('Ajouter un dossier local…','Add a local folder…')}</ButtonItem></PanelSectionRow>
            <PanelSectionRow><ButtonItem layout="below" description="GOG, itch.io, GitHub, Hydra-compatible, Gitea…" onClick={()=>{setView('sources');setWizardStep(4);}}>{tr('Ouvrir le gestionnaire de sources','Open the source manager')}</ButtonItem></PanelSectionRow>
            <PanelSectionRow><ButtonItem onClick={()=>setWizardStep(4)}>{tr('Continuer','Continue')}</ButtonItem></PanelSectionRow>
          </>}
          {wizardStep===4&&<>
            <PanelSectionRow><ButtonItem layout="below" description={tr('Vérification sans effet de Steam, des outils de compatibilité, du stockage et des sources','Check with no effect of Steam, the compatibility tools, the storage and the sources')} onClick={async()=>{setMsg(tr('Tests en cours…','Running tests…'));const r=await actionRpc('run_target_smoke', [], tr('Essais de la machine','Machine trials'));if(r?.rpc_error)return;const bad=(r?.checks||[]).filter((x:any)=>!x.ok&&x.severity!=='warn').length;setSmoke(r);setMsg(bad?said.warn(tr(`Diagnostic terminé · ${bad} ${bad>1?'points':'point'} à corriger`,`Check-up done · ${bad} ${bad>1?'issues':'issue'} to fix`)):said.ok(tr('Diagnostic cible réussi','Target check-up passed')));}}>{tr('Tester cette machine','Test this machine')}</ButtonItem></PanelSectionRow>
            <PanelSectionRow><ButtonItem onClick={async()=>{if(!(await persistSetting({controller_wizard_completed:true})))return;setWizardStep(0);replaceView('home');setMsg(said.ok(tr('Configuration initiale terminée','Initial setup complete')));}}>{tr('Terminer','Finish')}</ButtonItem></PanelSectionRow>
          </>}
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
  
}
