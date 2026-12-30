import { U, num } from '../core/sizeUnits';
import type { ScreenCtx } from '../app';
import { FederatedCatalogSources } from '../catalogFederationPanel';
import { useSteamLocale } from '../core/useSteamLocale';
import { tr } from '../core/i18n';
import { CxMessage, said } from '../ui/gd';
import { confirmDestructive } from '../core/destructiveConfirm';
import { gx } from '../core/gdLook';

export function SourceHealthDates({provider:p}: {provider:any}) {
  const locale=useSteamLocale();
  const stamp=(v:any)=>{
    const n=Number(v||0),date=new Date(n*1000);
    if(!n||!Number.isFinite(date.getTime()))return tr('jamais','never');
    return date.toLocaleString(locale);
  };
  return <>
    <div style={{opacity:0.65}}>{tr('Dernier contrôle : ','Last check: ')}{stamp(p?.last_checked_at)}</div>
    <div style={{opacity:0.65}}>{tr('Dernière synchro : ','Last sync: ')}{stamp(p?.last_sync_at)}</div>
    {p?.last_count != null && <div style={{opacity:0.65}}>{tr('Dernier nombre d’entrées observé : ','Last entry count seen: ')}{p.last_count}</div>}
  </>;
}

export function renderSourceDetail(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, PanelSection, PanelSectionRow, ProgressBar, TextField, actionRpc, passiveRpc, confirmAction, fillSourceFromPhone, fullscreen, goBack, header, itchKey, msg, openPairing, pickFile, pickFolder, providers, refresh, remoteSourceTypes, replaceView, setItchKey, setMsg, setMsgRaw, setSourceActionResult, setSourceBusy, setSrcAux, setSrcLocation, setSrcName, settings, sourceActionResult, sourceBusy, sourceLabel, srcAux, srcLocation, srcName, srcType, status, view } = ctx;

    const id = view.slice(7),
      p = providers.find((x: any) => x.id === id);
    if (!p) return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header('Source')}
        <PanelSection><PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)'}}>{tr('Cette source n’existe plus ou la liste vient d’être actualisée.','This source no longer exists or the list was just refreshed.')}</div></PanelSectionRow></PanelSection>
      </ControllerScreen>
    );
    const editableConfig = () => {
      const cfg: any = { name: srcName || id, type: p?.type || srcType };
      if (p?.type === 'localfolder') cfg.path = srcLocation;
      else if (p?.type === 'itch') cfg.butler_path = srcLocation;
      else if (p?.type === 'gog') { cfg.auth_path = srcLocation; cfg.gogdl_path = srcAux; }
      else if (p?.type === 'flathub') cfg.remote = srcLocation || 'flathub';
      else { cfg.url = srcLocation; if(p?.type==='manifest'&&srcAux.trim())cfg.resolver_url=srcAux.trim(); }
      return cfg;
    };
    const health = p?.loaded === false ? said.error(tr('Configuration invalide','Invalid configuration')) : p?.healthy === true ? said.ok(tr('Saine','Healthy')) : p?.healthy === false ? said.error(tr('Erreur','Error')) : tr('○ Non testée','○ Not tested');
    return (
      <ControllerScreen onBack={view !== 'home' ? goBack : undefined} fullscreen={fullscreen}>
        {header(p?.name || 'Source')}
        <PanelSection title={tr('État de la source','Source status')}>
          <PanelSectionRow>
            <div style={{ fontSize:'var(--gd-fs-meta,13px)', width: '100%', lineHeight: 1.5 }}>
              <b>{health}</b> · {sourceLabel[p?.type] || p?.type}
              <SourceHealthDates provider={p} />
              {p?.last_error && <div style={{ marginTop: 4, color: gx.error, wordBreak: 'break-word' }}>{p.last_error}</div>}
            </div>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below" description={tr('Contrôle la source sans modifier le Catalogue','Checks the source without changing the Catalog')} aria-disabled={(!!sourceBusy)||undefined}
              onClick={(event:any)=>{if(!!sourceBusy)return;return ((async () => {
                if(sourceBusy)return;setSourceBusy('test');setMsgRaw(tr('Test de la source…','Testing the source…'));
                try{
                  const r = await actionRpc('retest_source',[id],tr('Essai de la source','Trying the source'));
                  if(!r?.rpc_error)setMsg(r?.ok ? `${said.ok(tr('Source valide','Valid source'))}${r.count != null ? ` · ${r.count} ${r.count>1?tr('entrées','entries'):tr('entrée','entry')}` : ''}${r.elapsed_ms!=null?` · ${r.elapsed_ms} ms`:''}` : said.error(r?.error || tr('Échec','Failed')));
                  await refresh();
                }finally{setSourceBusy('');}
              }) as any)(event);}}
            >
              {tr('Retester','Test again')}
            </ButtonItem>
          </PanelSectionRow>
          {p?.loaded !== false && <PanelSectionRow>
            <ButtonItem layout="below"
              description={tr('Rafraîchit uniquement cette source. Une chute anormale du nombre d’entrées est refusée et l’ancien catalogue est conservé.','Refreshes only this source. An abnormal drop in the entry count is rejected and the old catalog is kept.')}
              aria-disabled={(!!sourceBusy)||undefined}
              onClick={(event:any)=>{if(!!sourceBusy)return;return ((async () => {
                if(sourceBusy)return;setSourceBusy('refresh');setSourceActionResult(null);setMsgRaw(tr('Démarrage du rafraîchissement…','Starting the refresh…'));
                try{
                  const started=await actionRpc('start_source_refresh_job',[id],tr('Actualisation de la source','Refreshing the source'),10000);
                  if(!started?.ok){if(!started?.rpc_error)setMsg(said.error(started?.error||tr('Échec','Failed')));return;}
                  let job=started.job||{};setSourceActionResult(job);
                  for(let i=0;i<1800;i++){
                    const phase=String(job?.phase||'');
                    if(['done','error','interrupted'].includes(phase))break;
                    await new Promise<void>((resolve)=>setTimeout(resolve,2000));
                    job=await passiveRpc('source_refresh_job_status',[],5000)||job;setSourceActionResult(job);
                  }
                  const r=job?.result||{};
                  if(String(job?.phase)==='done')setMsg(`${said.ok(tr('Source rafraîchie','Source refreshed'))} · ${r.provider_count ?? job.rows ?? 0} ${(r.provider_count ?? job.rows ?? 0)>1?tr('entrées','entries'):tr('entrée','entry')} · ${job.games||r.games||r.count||0} ${(job.games||r.games||r.count||0)>1?tr('jeux','games'):tr('jeu','game')}`);
                  else if(r?.preserved)setMsg(said.warn(`${r?.error||job?.error||tr('Réponse incomplète','Incomplete response')}${tr(' · catalogue conservé',' · catalog kept')}`));
                  else setMsg(said.error(job?.error||r?.error||tr('Rafraîchissement interrompu','Refresh interrupted')));
                  await refresh();
                }finally{setSourceBusy('');}
              }) as any)(event);}}
            >
              {tr('Rafraîchir cette source','Refresh this source')}
            </ButtonItem>
          </PanelSectionRow>}
        </PanelSection>
        <PanelSection title="Configuration">
          <PanelSectionRow>
            <TextField label={tr('Nom','Name')} value={srcName} onChange={(e: any) => setSrcName(e.target.value)} />
          </PanelSectionRow>
          <PanelSectionRow>
            <div style={{ fontSize:'var(--gd-fs-meta,13px)', opacity: 0.7 }}>{tr(`ID : ${id} · Type : `,`ID: ${id} · Type: `)}{sourceLabel[p?.type] || p?.type}</div>
          </PanelSectionRow>
          {p?.type==='localfolder'&&<PanelSectionRow><ButtonItem layout="below" description={srcLocation||tr('Aucun dossier choisi','No folder chosen')} onClick={async()=>{const v=await pickFolder(srcLocation||settings.install_root||status.home||'/');if(v)setSrcLocation(v);}}>{tr('Choisir le dossier…','Choose the folder…')}</ButtonItem></PanelSectionRow>}
          {p?.type==='itch'&&<PanelSectionRow><ButtonItem layout="below" description={srcLocation||tr('Détection automatique si vide','Detected automatically if empty')} onClick={async()=>{const v=await pickFile(srcLocation||status.home||'/');if(v)setSrcLocation(v);}}>{tr('Choisir butler…','Choose butler…')}</ButtonItem></PanelSectionRow>}
          {p?.type==='gog'&&<>
            <PanelSectionRow><ButtonItem layout="below" description={srcLocation||tr('Détection Heroic automatique si vide','Heroic detected automatically if empty')} onClick={async()=>{const v=await pickFile(srcLocation||status.home||'/',['json']);if(v)setSrcLocation(v);}}>{tr('Choisir l’auth Heroic…','Choose the Heroic auth…')}</ButtonItem></PanelSectionRow>
            <PanelSectionRow><ButtonItem layout="below" description={srcAux||tr('Détection gogdl automatique si vide','gogdl detected automatically if empty')} onClick={async()=>{const v=await pickFile(srcAux||status.home||'/');if(v)setSrcAux(v);}}>{tr('Choisir gogdl…','Choose gogdl…')}</ButtonItem></PanelSectionRow>
          </>}
          {settings.controller_advanced_manual&&['localfolder','itch','gog'].includes(String(p?.type||''))&&<PanelSectionRow><TextField label={tr('Chemin manuel (avancé)','Manual path (advanced)')} value={srcLocation} onChange={(e:any)=>setSrcLocation(e.target.value)}/></PanelSectionRow>}
          {settings.controller_advanced_manual&&p?.type==='gog'&&<PanelSectionRow><TextField label={tr('gogdl manuel (avancé)','Manual gogdl (advanced)')} value={srcAux} onChange={(e:any)=>setSrcAux(e.target.value)}/></PanelSectionRow>}
          {p?.type==='manifest'&&<PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.7}}>{tr(`Service de liens : ${srcAux?'adresse réglée':'trouvé à la même adresse que la source'}`,`Link service: ${srcAux?'address set':'found at the source’s own address'}`)}</div></PanelSectionRow>}
          {settings.controller_advanced_manual&&p?.type==='manifest'&&<PanelSectionRow><TextField label={tr('Adresse du service de liens (avancé)','Link service address (advanced)')} value={srcAux} onChange={(e:any)=>setSrcAux(e.target.value)}/></PanelSectionRow>}
          {p?.type === 'flathub' && (
            <PanelSectionRow><TextField label="Remote Flatpak" value={srcLocation} onChange={(e: any) => setSrcLocation(e.target.value)} /></PanelSectionRow>
          )}
          {remoteSourceTypes.includes(String(p?.type || '')) && (<>
            <PanelSectionRow><TextField label="URL HTTPS" value={srcLocation} onChange={(e: any) => setSrcLocation(e.target.value)} /></PanelSectionRow>
            <PanelSectionRow><ButtonItem layout="below" description={tr('QR code : adresse ou réglages complets de la source ; puis Tester / Enregistrer','QR code: address or the source’s full settings; then Test / Save')} onClick={()=>fillSourceFromPhone(false)}>{tr('Recevoir une nouvelle adresse depuis mon téléphone…','Get a new address from my phone…')}</ButtonItem></PanelSectionRow>
          </>)}
          {sourceBusy&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)'}}>{(()=>{
            const j=sourceBusy==='refresh'?(sourceActionResult||{}):{};const sub=String(j.provider_phase||'');
            const bd=Number(j.bytes_done||0),bt=Number(j.bytes_total||0),idone=Number(j.items_done||0),itotal=Number(j.items_total||0);
            const pct=bt>0?Math.min(100,100*bd/bt):itotal>0?Math.min(100,100*idone/itotal):0;
            const mib=(n:number)=>num(n/1024/1024,n>=10*1024*1024?1:2);
            const mo=` ${U[2]}`;   // In the console's language (core/sizeUnits)
            const label=sourceBusy!=='refresh'?tr('Opération source en cours…','Source operation in progress…'):sub==='download'?`${tr('Téléchargement','Downloading')} · ${mib(bd)}${bt?` / ${mib(bt)}${mo}`:mo}`:sub==='parsing'?tr('Lecture de la source…','Reading the source…'):sub==='parsed'?tr('Source lue','Source read'):sub==='normalizing'?`${tr('Normalisation','Normalizing')} · ${idone}/${itotal||'?'}`:sub==='projecting'?tr('Projection des versions…','Projecting versions…'):String(j.phase)==='grouping'?tr('Regroupement des versions…','Grouping versions…'):String(j.phase)==='merge'?tr('Fusion et sauvegarde du catalogue…','Merging and saving the catalog…'):j.current||tr('Préparation…','Preparing…');
            return <><b>{label}</b><ProgressBar nProgress={pct} indeterminate={!(bt>0||itotal>0)}/>{sourceBusy==='refresh'&&Number(j.rows||0)>0&&<div style={{opacity:.6,marginTop:3}}>{((Number(j.rows||0))+' '+((Number(j.rows||0))>1?tr('lignes déjà conservées','rows already kept'):tr('ligne déjà conservée','row already kept')))}</div>}</>;
          })()}</div></PanelSectionRow>}
          <PanelSectionRow>
            <ButtonItem layout="below" aria-disabled={(!!sourceBusy)||undefined}
              description={tr('Teste la nouvelle configuration ; l’ancienne reste active si le test échoue','Tests the new configuration; the old one stays active if the test fails')}
              onClick={(event:any)=>{if(!!sourceBusy)return;return ((async () => {
                if(sourceBusy)return;setSourceBusy('save');setMsgRaw(tr('Test puis enregistrement…','Testing, then saving…'));
                try{
                  const r = await actionRpc('validate_and_update_source_config',[id,editableConfig()],tr('Enregistrement de la source','Saving the source'));
                  if (r?.ok) {
                    setMsg(`${said.ok(tr('Configuration testée et enregistrée','Configuration tested and saved'))}${r.count!=null?` · ${r.count} ${r.count>1?tr('entrées','entries'):tr('entrée','entry')}`:''}`);
                    await refresh();
                  } else if(!r?.rpc_error)setMsg(said.error(r?.error || tr('Configuration refusée','Configuration rejected')));
                }finally{setSourceBusy('');}
              }) as any)(event);}}
            >
              {tr('Tester et enregistrer','Test and save')}
            </ButtonItem>
          </PanelSectionRow>
        </PanelSection>
        {p?.type === 'itch' && (
          <PanelSection title={tr('Compte itch.io','itch.io account')}>
            {settings.controller_advanced_manual&&<PanelSectionRow>
              <TextField label={tr('Clé API itch.io (avancé, non enregistrée)','itch.io API key (advanced, not saved)')} bIsPassword value={itchKey} onChange={(e:any)=>setItchKey(e.target.value)}/>
            </PanelSectionRow>}
            <PanelSectionRow><ButtonItem layout="below" description={tr('Fichier qui contient la clé de la source','File that holds the source’s key')} onClick={async()=>{const f=await pickFile(status.home||'/',['txt','json']);if(!f)return;setMsg(tr('Connexion à itch.io…','Connecting to itch.io…'));const r=await actionRpc('itch_login_file',[id,f],tr('Connexion à itch.io','Signing in to itch.io'));setMsg(r?.ok?`${said.ok(tr('Connecté : ','Connected: '))}${r.profile?.user||r.profile?.id}`:said.error(r?.error||tr('Échec','Failed')));await refresh();}}>{tr('Importer la clé depuis un fichier…','Import the key from a file…')}</ButtonItem></PanelSectionRow>
            <PanelSectionRow><ButtonItem layout="below" description={tr('QR code : coller la clé API itch.io sur le téléphone','QR code: paste the itch.io API key on your phone')} onClick={async()=>{const r=await openPairing('itch',tr('Clé API itch.io','itch.io API key'),id);if(r?.ok){setMsg(said.ok(tr(`Connecté${r.profile?' : '+r.profile:''}`,`Connected${r.profile?': '+r.profile:''}`)));await refresh();}}}>{tr('Envoyer la clé depuis mon téléphone…','Send the key from my phone…')}</ButtonItem></PanelSectionRow>
            {(settings.controller_advanced_manual||!!itchKey)&&<PanelSectionRow>
              <ButtonItem layout="below"
                description={p.connected ? tr('Un profil butler existe déjà','A butler profile already exists') : tr('itch.io → Paramètres → Clés API','itch.io → Settings → API keys')}
                onClick={async () => {
                  setMsg(tr('Connexion à itch.io…','Connecting to itch.io…'));
                  const r = await actionRpc('itch_login',[id,itchKey],tr('Connexion à itch.io','Signing in to itch.io'));
                  setItchKey('');
                  setMsg(r?.ok ? `${said.ok(tr('Connecté : ','Connected: '))}${r.profile?.user || r.profile?.id}` : said.error(r?.error || tr('Échec','Failed')));
                  await refresh();
                }}
              >
                {tr('Connecter le compte itch.io','Connect the itch.io account')}
              </ButtonItem>
            </PanelSectionRow>}
          </PanelSection>
        )}
        {p?.type==='manifest' && <FederatedCatalogSources sourceId={id} actionRpc={actionRpc} confirmAction={confirmAction} refresh={refresh} setMsg={setMsg} />}
        <PanelSection title={tr('Actions','Actions')}>
          {/* Source priority (order). Ties between releases of equal date follow it. Both rows stay mounted. */}
          {(()=>{const pos=providers.findIndex((x:any)=>x.id===id),count=providers.length;const move=async(delta:number)=>{
            if((delta<0&&pos<=0)||(delta>0&&pos>=count-1))return;
            const r=await actionRpc('move_source',[id,delta],tr('Priorité de la source','Source priority'));
            if(!r?.ok){if(!r?.rpc_error)setMsg(said.error(r?.error||tr('Échec','Failed')));return;}
            await refresh();setMsg(said.ok(tr(`Priorité ${r.position}/${r.count} · appliquée à la prochaine synchronisation du catalogue`,`Priority ${r.position}/${r.count} · applied at the next catalog sync`)));};
            return <>
              <PanelSectionRow><ButtonItem layout="below" aria-disabled={pos<=0||undefined} description={tr(`Priorité actuelle : ${pos+1}/${count} · départage les versions de même date`,`Current priority: ${pos+1}/${count} · breaks ties between versions of the same date`)} onClick={()=>move(-1)}>{tr('Monter la priorité','Raise priority')}</ButtonItem></PanelSectionRow>
              <PanelSectionRow><ButtonItem aria-disabled={pos>=count-1||undefined} onClick={()=>move(1)}>{tr('Baisser la priorité','Lower priority')}</ButtonItem></PanelSectionRow>
            </>;})()}
          <PanelSectionRow>
            <ButtonItem
              onClick={async () => {
                const r=await actionRpc('toggle_source',[id,p?.enabled === false],tr('Activation de la source','Turning the source on'));
                if(!r?.ok){if(!r?.rpc_error)setMsg(said.error(r?.error||tr('Échec','Failed')));return;}
                await refresh();setMsg(said.ok(tr(`Source ${p?.enabled===false?'activée':'désactivée'}`,`Source ${p?.enabled===false?'enabled':'disabled'}`)));replaceView('sources');
              }}
            >
              {p?.enabled === false ? tr('Activer','Enable') : tr('Désactiver','Disable')}
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem
              onClick={async () => {
                if (!await confirmDestructive(tr('Supprimer la source','Remove the source'),tr('Supprimer la source « ' + (p?.name || id) + ' » ?','Remove the source “' + (p?.name || id) + '”?'),tr('Supprimer','Remove'))) return;
                const r=await actionRpc('remove_source',[id],tr('Suppression de la source','Removing the source'));
                if(!r?.ok){if(!r?.rpc_error)setMsg(said.error(r?.error||tr('Échec','Failed')));return;}
                await refresh();setMsg(said.ok(tr('Source supprimée','Source removed')));replaceView('sources');
              }}
            >
              {tr('Supprimer','Remove')}
            </ButtonItem>
          </PanelSectionRow>
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
  
}
