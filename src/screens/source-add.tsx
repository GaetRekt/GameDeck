import type { ScreenCtx } from '../app';
import { tr } from '../core/i18n';
import { CxMessage, said } from '../ui/gd';
import { gx } from '../core/gdLook';
/** The folder or the files a source reads on this console, by its kind: chosen the same way when it is added and when it is changed. */
export function sourceFiles({ ButtonItem, PanelSectionRow, pickFile, pickFolder, setSrcAux, setSrcLocation, settings, srcAux, srcLocation, status }: ScreenCtx, type: string, folder: string): any {
  return <>
      {type==='localfolder'&&<PanelSectionRow><ButtonItem layout="below" description={srcLocation||tr('Aucun dossier choisi','No folder chosen')} onClick={async()=>{const v=await pickFolder(srcLocation||settings.install_root||status.home||'/');if(v)setSrcLocation(v);}}>{folder}</ButtonItem></PanelSectionRow>}
      {type==='itch'&&<PanelSectionRow><ButtonItem layout="below" description={srcLocation||tr('Détection automatique si vide','Detected automatically if empty')} onClick={async()=>{const v=await pickFile(srcLocation||status.home||'/');if(v)setSrcLocation(v);}}>{tr('Choisir butler…','Choose butler…')}</ButtonItem></PanelSectionRow>}
      {type==='gog'&&<>
        <PanelSectionRow><ButtonItem layout="below" description={srcLocation||tr('Détection Heroic automatique si vide','Heroic detected automatically if empty')} onClick={async()=>{const v=await pickFile(srcLocation||status.home||'/',['json']);if(v)setSrcLocation(v);}}>{tr('Choisir l’auth Heroic…','Choose the Heroic auth…')}</ButtonItem></PanelSectionRow>
        <PanelSectionRow><ButtonItem layout="below" description={srcAux||tr('Détection gogdl automatique si vide','gogdl detected automatically if empty')} onClick={async()=>{const v=await pickFile(srcAux||status.home||'/');if(v)setSrcAux(v);}}>{tr('Choisir gogdl…','Choose gogdl…')}</ButtonItem></PanelSectionRow>
      </>}
  </>;
}
export function renderSourceAdd(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, PanelSection, PanelSectionRow, ProgressBar, TextField, actionRpc, cycleSource, fillSourceFromPhone, fullscreen, goBack, header, msg, refresh, remoteSourceTypes, replaceView, setMsg, setMsgRaw, setSourceActionResult, setSourceBusy, setSrcAux, setSrcId, setSrcLocation, setSrcName, settings, sourceActionResult, sourceBusy, sourceLabel, srcAux, srcId, srcLocation, srcName, srcType } = ctx;

    const draft = (persist=false) => {
      const cfg: any = {
        id: srcId.trim() || (persist ? `${srcType}-${Date.now().toString(36)}` : 'test'),
        name: srcName.trim() || sourceLabel[srcType] || srcType,
        type: srcType,
      };
      if (!persist) cfg._ephemeral = true;
      if (srcType === 'localfolder') cfg.path = srcLocation;
      else if (srcType === 'itch') cfg.butler_path = srcLocation;
      else if (srcType === 'gog') { cfg.auth_path = srcLocation; cfg.gogdl_path = srcAux; }
      else if (srcType === 'flathub') cfg.remote = srcLocation || 'flathub';
      else { cfg.url = srcLocation; if(srcType==='manifest'&&srcAux.trim())cfg.resolver_url=srcAux.trim(); }
      return cfg;
    };
    const testSource = async () => {
      if (sourceBusy) return;
      setSourceBusy('test'); setSourceActionResult(null); setMsgRaw(tr('Test de la source…','Testing the source…'));
      try {
        const r = await actionRpc('test_source_config', [draft(false)], tr('Essai de la source','Trying the source'), 25000);
        setSourceActionResult(r || {ok:false,error:tr('Réponse vide','Empty response')});
        if (r?.ok) {
          const count=r.count == null ? '' : ` · ${r.count} ${r.count>1?tr('entrées','entries'):tr('entrée','entry')}${r.limited?tr(' (aperçu limité)',' (limited preview)'):''}`;
          setMsg(said.ok(`${sourceLabel[r.type] || r.type}${count}${r.elapsed_ms!=null?` · ${r.elapsed_ms} ms`:''}`));
        } else if (!r?.rpc_error) setMsg(said.error(r?.error || tr('Test impossible','Test failed')));
      } finally { setSourceBusy(''); }
    };
    const addSource = async () => {
      if (sourceBusy) return;
      setSourceBusy('add'); setSourceActionResult(null); setMsgRaw(tr('Test puis ajout de la source…','Testing, then adding the source…'));
      try {
        const cfg=draft(true);
        const r = await actionRpc('validate_and_add_source_config', [cfg], tr('Ajout de la source','Adding the source'), 30000);
        setSourceActionResult(r || {ok:false,error:tr('Réponse vide','Empty response')});
        if (!r?.ok) { if(!r?.rpc_error)setMsg(said.error(r?.error || tr('Source refusée','Source rejected'))); return; }
        setMsg(`${said.ok(tr('Source testée et ajoutée','Source tested and added'))}${r.count!=null?` · ${r.count} ${r.count>1?tr('entrées','entries'):tr('entrée','entry')}`:''}`);
        await refresh(); replaceView('sources');
      } finally { setSourceBusy(''); }
    };
    return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Ajouter une source','Add a source'))}
        <PanelSection>
          <PanelSectionRow><TextField label={tr('Nom','Name')} value={srcName} onChange={(e: any) => setSrcName(e.target.value)} /></PanelSectionRow>
          {settings.controller_advanced_manual&&<PanelSectionRow><TextField label={tr('Identifiant (avancé)','ID (advanced)')} value={srcId} onChange={(e:any)=>setSrcId(e.target.value)}/></PanelSectionRow>}
          <PanelSectionRow><ButtonItem onClick={cycleSource}>{tr('Type : ','Type: ')}{sourceLabel[srcType] || srcType}</ButtonItem></PanelSectionRow>
          {sourceFiles(ctx,srcType,tr('Choisir le dossier source…','Choose the source folder…'))}
          {remoteSourceTypes.includes(srcType)&&<PanelSectionRow><TextField label="URL HTTPS" value={srcLocation} onChange={(e:any)=>setSrcLocation(e.target.value)}/></PanelSectionRow>}
          {remoteSourceTypes.includes(srcType)&&<PanelSectionRow><ButtonItem layout="below" description={tr('QR code : coller l’adresse ou les réglages complets de la source ; le Catalogue la teste puis l’enregistre','QR code: paste the address or the source’s full settings; the Catalog tests the source, then saves it')} onClick={()=>fillSourceFromPhone(true)}>{tr('Ajouter depuis mon téléphone…','Add from my phone…')}</ButtonItem></PanelSectionRow>}
          {srcType==='flathub'&&<PanelSectionRow><ButtonItem onClick={()=>setSrcLocation(srcLocation==='flathub-beta'?'flathub':'flathub-beta')}>Remote Flatpak : {srcLocation||'flathub'}</ButtonItem></PanelSectionRow>}
          {settings.controller_advanced_manual&&['localfolder','itch','gog'].includes(srcType)&&<PanelSectionRow><TextField label={tr('Chemin manuel (avancé)','Manual path (advanced)')} value={srcLocation} onChange={(e:any)=>setSrcLocation(e.target.value)}/></PanelSectionRow>}
          {settings.controller_advanced_manual&&srcType==='gog'&&<PanelSectionRow><TextField label={tr('gogdl manuel (avancé)','Manual gogdl (advanced)')} value={srcAux} onChange={(e:any)=>setSrcAux(e.target.value)}/></PanelSectionRow>}
          {settings.controller_advanced_manual&&srcType==='manifest'&&<PanelSectionRow><TextField label={tr('Adresse du service de liens (avancé)','Link service address (advanced)')} value={srcAux} onChange={(e:any)=>setSrcAux(e.target.value)}/></PanelSectionRow>}
          {sourceBusy&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)'}}>{sourceBusy==='test'?tr('Test de la source…','Testing the source…'):tr('Validation et ajout…','Checking and adding…')}<ProgressBar nProgress={0} indeterminate /></div></PanelSectionRow>}
          {sourceActionResult&&!sourceBusy&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)',wordBreak:'break-word'}}><b>{sourceActionResult.ok?said.ok(tr('Dernier test réussi','Last test passed')):said.error(tr('Dernier test échoué','Last test failed'))}</b>{sourceActionResult.type?` · ${sourceLabel[sourceActionResult.type]||sourceActionResult.type}`:''}{sourceActionResult.count!=null?` · ${sourceActionResult.count} ${sourceActionResult.count>1?tr('entrées','entries'):tr('entrée','entry')}`:''}{sourceActionResult.elapsed_ms!=null?` · ${sourceActionResult.elapsed_ms} ms`:''}{sourceActionResult.transport?` · via ${sourceActionResult.transport}`:''}{sourceActionResult.bytes?` · ${Math.round(Number(sourceActionResult.bytes)/1024)} ${'Kio'}`:''}{sourceActionResult.error?<div style={{marginTop:4,color:gx.error}}>{sourceActionResult.error}</div>:null}</div></PanelSectionRow>}
          <PanelSectionRow><ButtonItem layout="below" aria-disabled={(!!sourceBusy)||undefined} description={tr('Vérifie la configuration sans la sauvegarder','Checks the configuration without saving it')} onClick={(event:any)=>{if(!!sourceBusy)return;return ((testSource) as any)(event);}}>{tr('Tester uniquement','Test only')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" aria-disabled={(!!sourceBusy)||undefined} description={tr('Teste d’abord la source ; elle n’est enregistrée que si le test réussit','Tests the source first; it’s saved only if the test passes')} onClick={(event:any)=>{if(!!sourceBusy)return;return ((addSource) as any)(event);}}>{tr('Tester et ajouter','Test and add')}</ButtonItem></PanelSectionRow>
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
  
}
