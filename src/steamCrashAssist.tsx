import { useEffect, useState } from 'react';
import { Focusable, ModalRoot } from '@decky/ui';
import { GdButton } from './ui/gd';   // the console's one button, as everywhere else
import { showModalWithFocusReturn } from './core/focusReturn';
import { socketCallable as callable } from './core/socketText';
import { changeShortcutProgram } from './core/movedProgram';
import { rpc, shortcutInfo } from './steamCatalogState';
import { runSteamShortcut } from './steamCatalogShortcut';
import { sanitizeFrontendError } from './core/frontendError';
import { traceUi } from './core/uiTrace';
import { showManageMenu } from './steamLikeManage';
import { openToolInstall } from './core/steamToolInstall';
import { tr, said } from './core/i18n';
import { U, num } from './core/sizeUnits';
import { LaunchCausesCard, launchCauses } from './core/launchCauses';
import { gx } from './core/gdLook';

let lastOffer='';
/** The launcher shortcuts of the game that stopped, kept when Steam really has them: a game that starts by
 * its launcher (four Call of Duty) is offered that launcher first. */
export function stopLauncherPlays(rows:any):{pair:string;name:string;appId:number}[]{
  const out:{pair:string;name:string;appId:number}[]=[];
  const present=(id:number)=>{try{const store=(window as any).appStore;return !!(store?.GetAppOverviewByAppID?.(id)||store?.m_mapApps?.get?.(id));}catch{return false;}};
  for(const row of Array.isArray(rows)?rows:[]){
    const name=String(typeof row?.name==='string'?row.name:'').trim().slice(0,40),pair=String(row?.pair_id||'');
    if(!name||!/^community-[0-9a-f]{24}$/.test(pair)||!Array.isArray(row?.app_ids))continue;
    const appId=row.app_ids.find((id:any)=>Number.isInteger(id)&&id>=0x80000000&&id<=0xffffffff&&present(id));
    if(appId!==undefined&&!out.some(x=>x.appId===appId))out.push({pair,name,appId});
  }
  return out.slice(0,2);
}
/** One retry is advised, and has the focus; the others wait under « Autres essais ».
 * GameDeck already learnt from this stop (domains/crash_assist.learn_start: the next start takes another Proton when
 * this one failed), so the advised retry is the game as GameDeck now sets it — unless the program and its runner do not
 * match: a Linux program run through Wine, UMU or Proton, a Windows one run as Linux. Null when a launcher, a missing
 * Proton or a cause GameDeck can treat (components, a check of the files) comes first: that button is the advice. */
export function crashAdvice(info:any,tools:any[]):{runner:string;compat:string}|null{
  if(!info?.managed||stopLauncherPlays(info?.launchers).length||Number(info?.proton_install)>0)return null;
  if(launchCauses(info).some(c=>c.action==='components'||c.action==='verify'))return null;   // the cause's own button is the advice
  const runner=String(info?.runner||'');
  if(info?.program==='native'&&runner!=='native')return {runner:'native',compat:''};
  if(info?.program==='windows'&&runner==='native')return tools.length?{runner:'proton',compat:String(tools[0]?.path||'')}:{runner:'umu',compat:''};
  return {runner:'',compat:''};
}
function CrashAssistModal({closeModal,appId,info}:any){
  const [tools,setTools]=useState<any[]>([]);const [busy,setBusy]=useState('');const [msg,setMsg]=useState('');
  useEffect(()=>{if(info?.managed)void rpc('get_compatibility_tools')().then((x:any)=>setTools(Array.isArray(x)?x:[])).catch(()=>setTools([]));},[]);
  const [others,setOthers]=useState(false);const advice=crashAdvice(info,tools);
  const retry=async(runner:string,compat='')=>{
    if(!info?.game_id)return;
    if(!runner){closeModal?.();setTimeout(()=>{if(!runSteamShortcut(Number(appId)))console.warn('[GameDeck] crash assist: RunGame indisponible');},250);return;}
    setBusy(tr(`Essai ${runner}…`,`Trying ${runner}…`));setMsg('');
    try{
      const r=await rpc('set_game_options')(info.game_id,runner,compat);
      if(!r?.ok){setMsg(said.error(r?.error||tr('Runner non modifié','Runner not changed')));return;}
      closeModal?.();setTimeout(()=>{if(!runSteamShortcut(Number(appId)))console.warn('[GameDeck] crash assist: RunGame indisponible');},250);
    }catch(e:any){setMsg(said.error(sanitizeFrontendError(e?.message||e||tr('Erreur','Error'))));}
    finally{setBusy('');}
  };
  const Root:any=ModalRoot;const exact=info?.exit_code!==null&&info?.exit_code!==undefined;const dim=busy?{opacity:.62}:undefined;
  // A Windows program is not offered « natif », nor a Linux one Wine, UMU or Proton: the choice under the focus could only fail again.
  const windows=info?.program==='windows',native=info?.program==='native';
  const launchers=info?.managed?stopLauncherPlays(info?.launchers):[];
  return <Root closeModal={closeModal} onCancel={closeModal}>
    <Focusable autoFocus flow-children="column" style={{display:'flex',flexDirection:'column',gap:9,minWidth:500,maxWidth:680}}>
      <div style={{fontSize:20,fontWeight:700}}>{tr('Le jeu s’est arrêté','The game stopped')}</div>
      <div style={{fontSize:'var(--gd-fs-meta,16px)',lineHeight:1.45,opacity:.85}}>
        <b>{info?.title||tr('Jeu','Game')}</b>{tr(' s’est fermé après ',' closed after ')}{Number(info?.seconds||0)} s{exact?'':tr(' : il a sans doute planté',': it probably crashed')}.{' '}
        {info?.managed?tr('Il peut être relancé :','You can start it again:'):tr('Ce jeu n’a pas été installé par le Catalogue : le Catalogue ne change pas ses réglages de lui-même.','The Catalog did not install this game: it does not change its settings by itself.')}
      </div>
      {info?.managed&&advice&&<GdButton preferredFocus data-gd-crash-advised aria-disabled={!!busy||undefined} style={dim} onClick={()=>{if(!busy)void retry(advice.runner,advice.compat);}}>{tr('Réessayer (réglage conseillé)','Try again (advised setting)')}</GdButton>}
      {launchers.length>0&&<div data-gd-crash-launcher style={{fontSize:'var(--gd-fs-meta,16px)',lineHeight:1.45}}>{tr('Ce jeu se lance par son lanceur :','This game starts through its launcher:')}</div>}
      {launchers.map(play=><GdButton key={play.pair} data-gd-crash-launcher-play={play.pair} aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(busy)return;
        if(runSteamShortcut(play.appId))closeModal?.();else setMsg(said.error(tr(`${play.name} ne s’ouvre pas : réessayer, ou ouvrir Catalogue › Clients tiers.`,`${play.name} does not open: try again, or open Catalog › Third-party clients.`)));}}>{tr('Jouer via','Play via')} {play.name}</GdButton>)}
      {!!info?.hint&&<div data-gd-crash-hint style={{fontSize:'var(--gd-fs-meta,16px)',lineHeight:1.45}}>{String(info.hint)}</div>}
      {/* Closed within 15 s — the causes its logs tell, and GameDeck's action when there is one. */}
      <LaunchCausesCard info={info} rpc={rpc}/>
      {/* The missing Proton is one press away — Steam's own installation window, where the player confirms. */}
      {Number(info?.proton_install)>0&&<GdButton data-gd-crash-proton-install onClick={()=>{if(openToolInstall(Number(info.proton_install)))closeModal?.();else setMsg(said.error(tr('Steam n’a pas ouvert l’installation : installer « Proton 10.0 » depuis la bibliothèque Steam (Outils).','Steam did not open the install: install “Proton 10.0” from your Steam library (Tools).')));}}>{tr('Installer « Proton 10.0 » depuis Steam','Install “Proton 10.0” from Steam')}</GdButton>}
      {info?.managed&&<GdButton data-gd-crash-others aria-expanded={others} onClick={()=>setOthers(!others)}>{tr('Autres essais','Other tries')}</GdButton>}
      {info?.managed&&others&&<>
        {exact&&<div style={{fontSize:'var(--gd-fs-meta,16px)',opacity:.7}}>{tr(`Code de sortie : ${info.exit_code}`,`Exit code: ${info.exit_code}`)}</div>}
        {!windows&&<GdButton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)void retry('native');}}>{tr('Réessayer en version Linux','Retry as a Linux game')}</GdButton>}
        {!native&&<GdButton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)void retry('wine');}}>{tr('Réessayer avec Wine','Retry with Wine')}</GdButton>}
        {!native&&<GdButton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)void retry('umu');}}>{tr('Réessayer avec UMU','Retry with UMU')}</GdButton>}
        {!native&&tools.length===1&&<GdButton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)void retry('proton',String(tools[0].path||''));}}>{tr('Réessayer avec Proton','Retry with Proton')} · {String(tools[0].name||tools[0].path||tr('outil','tool'))}</GdButton>}
        {/* Several versions: one button that opens them — there were up to eight buttons here, one per version. */}
        {!native&&tools.length>1&&<GdButton data-gd-crash-proton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={(event:any)=>{if(busy)return;
          const shown=showManageMenu(event?.currentTarget,tr('Réessayer avec Proton','Retry with Proton'),tools.map((t:any,index:number)=>({label:String(t.name||t.path||tr('outil','tool'))+(tools.findIndex((other:any)=>String(other.name||other.path)===String(t.name||t.path))===index?'':' · '+String(t.path||index)),onSelected:()=>retry('proton',String(t.path||''))})));
          if(!shown)setMsg(said.error(tr('Menu indisponible','Menu unavailable')));}}>{tr('Réessayer avec Proton…','Retry with Proton…')}</GdButton>}
        {!!info?.catalog_id&&<GdButton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)openExecutableRecoveryDialog(Number(appId||0),String(info.catalog_id||''));}}>{tr('Choisir le programme à lancer','Choose the program to start')}</GdButton>}
      </>}
      {!info?.managed&&<div style={{fontSize:'var(--gd-fs-meta,16px)',opacity:.7}}>{info?.catalog_id?tr('Le Catalogue ne change pas la compatibilité de ce jeu de lui-même. Le programme à lancer peut être choisi ci-dessous ; les réglages Steam du raccourci restent.','The Catalog does not change this game’s compatibility by itself. You can choose the program to start below; the shortcut’s Steam settings stay.'):tr('Pour changer sa compatibilité : dans Steam, Propriétés du jeu › Compatibilité.','To change its compatibility: in Steam, the game’s Properties › Compatibility.')}</div>}
      {!info?.managed&&!!info?.catalog_id&&<GdButton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)openExecutableRecoveryDialog(Number(appId||0),String(info.catalog_id||''));}}>{tr('Choisir le programme à lancer','Choose the program to start')}</GdButton>}
      {(busy||msg)&&<div style={{fontSize:'var(--gd-fs-meta,16px)'}}>{busy||msg}</div>}
      <GdButton onClick={()=>closeModal?.()}>{tr('Fermer','Close')}</GdButton>
    </Focusable>
  </Root>;
}

export function handleCrashAssist(appId:number,r:any){
  const info=r?.crash_assist;if(!info?.offer)return;
  const key=`${appId}:${info?.ended_at||''}:${Date.now()>>10}`;
  if(lastOffer&&lastOffer.startsWith(`${appId}:`))return;lastOffer=key;setTimeout(()=>{if(lastOffer===key)lastOffer='';},5000);
  traceUi('crash assist',`app ${appId} · ${info?.title||'jeu'} · ${info?.reason||'suspect'} · ${info?.seconds||0}s · exit=${info?.exit_code??'?'}`);
  dismissCrashAssist();
  try{openDialog=showModalWithFocusReturn(<CrashAssistModal appId={appId} info={info}/>);}catch(e){console.error('[GameDeck] crash assist modal',sanitizeFrontendError(e));}
}

// One window at most. Seen on a console: six stops in a row left six windows one over the
// other, and they stayed over the game once it started again — B had to be pressed six times before its menu showed.
let openDialog:any=null;
/** Closes the window of an earlier stop: when another stop is told, and when a game starts. */
export function dismissCrashAssist(){const dialog=openDialog;openDialog=null;try{dialog?.Close?.();}catch{}}

export function formatExeSize(value:any){const n=Number(value||0);if(!Number.isFinite(n)||n<=0)return '';const mib=n/(1024*1024);return mib>=1024?`${num(mib/1024,1)} ${U[3]}`:`${num(mib,mib>=100?0:1)} ${U[2]}`;}   // « 1,5 Go » / « 1.5 GB »
async function recoveryRpc(name:string,...args:any[]):Promise<any>{
  try{return await (callable as any)(name)(...args);}catch(e:any){return {ok:false,error:sanitizeFrontendError(e?.message||e||tr('Le Catalogue ne répond pas','The Catalog is not answering'))};}
}
function ExecutableRecoveryModal({closeModal,appId,catalogId}:any){
  const [state,setState]=useState<any>({loading:true,candidates:[],history:[]});const [busy,setBusy]=useState('');const [msg,setMsg]=useState('');
  const load=async()=>{const r=await recoveryRpc('get_executable_recovery_for_catalog',catalogId);setState(r?.ok?{...r,loading:false}:{loading:false,candidates:[],history:[],error:r?.error||tr('Chargement impossible','Could not load')});};
  useEffect(()=>{void load();},[catalogId]);
  const apply=async(path:string,rollback=false)=>{
    if(busy)return;setBusy(path||'rollback');setMsg('');
    try{
      const r=rollback?await recoveryRpc('rollback_executable_recovery_for_catalog',catalogId):await recoveryRpc('set_executable_recovery_for_catalog',catalogId,path);
      if(!r?.ok){setMsg(said.error(r?.error||tr('Modification refusée','Change refused')));return;}
      if(r?.requires_steam_update){
        // Only the target is changed, at the player's own request: the start folder and Steam's options stay
        const why=await changeShortcutProgram({rpc:recoveryRpc,info:shortcutInfo},appId,catalogId,r);
        if(why){setMsg(said.error(why));return;}
      }
      setMsg(said.ok(tr(`Lanceur ${rollback?'restauré':'sélectionné'} · Démarrer dans et options Steam conservés`,`Launcher ${rollback?'restored':'selected'} · Start In and Steam options kept`)));await load();
    }finally{setBusy('');}
  };
  const rows=Array.isArray(state?.candidates)?state.candidates:[];
  return <ModalRoot closeModal={closeModal} onCancel={closeModal}>
    <Focusable autoFocus flow-children="column" style={{display:'flex',flexDirection:'column',gap:8,minWidth:600,maxWidth:850,maxHeight:'78vh',overflowY:'auto'}}>
      <div style={{fontSize:20,fontWeight:700}}>{tr('Choisir le programme à lancer','Choose the program to start')}</div>
      <div style={{fontSize:'var(--gd-fs-meta,16px)',opacity:.78,lineHeight:1.4}}>{tr('Seuls les programmes trouvés dans le dossier du jeu sont proposés. La compatibilité choisie et les réglages Steam du raccourci restent.','Only the programs found in the game’s folder are offered. The chosen compatibility and the shortcut’s Steam settings stay.')}</div>
      {state?.loading&&<div style={{fontSize:'var(--gd-fs-meta,16px)',opacity:.7}}>{tr('Recherche des programmes du jeu…','Looking for the game’s programs…')}</div>}
      {state?.error&&<div role="alert" style={{fontSize:'var(--gd-fs-meta, clamp(16px, calc(100vh * 16 / 844), 16px))',color:gx.error}}>{state.error}</div>}
      {!state?.loading&&!state?.error&&rows.length===0&&<div style={{fontSize:'var(--gd-fs-meta,16px)',opacity:.7}}>{tr('Aucun programme trouvé dans le dossier du jeu.','No program found in the game’s folder.')}</div>}
      {rows.map((row:any)=><GdButton key={String(row.path)} aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)void apply(String(row.path||''));}}>{row.history&&!row.current?'↶ ':''}{String(row.relative||row.path||tr('exécutable','program'))}{row.current?tr(' · actuel',' · current'):''}{row.size?` · ${formatExeSize(row.size)}`:''}</GdButton>)}
      {Array.isArray(state?.history)&&state.history.length>0&&<GdButton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)void apply('',true);}}>{tr('↶ Revenir au programme d’avant','↶ Go back to the program before')}</GdButton>}
      {(busy||msg)&&<div style={{fontSize:'var(--gd-fs-meta,16px)'}}>{busy?tr('Application…','Applying…'):msg}</div>}
      <GdButton aria-disabled={!!busy||undefined} style={busy?{opacity:.62}:undefined} onClick={()=>{if(!busy)closeModal?.();}}>{tr('Fermer','Close')}</GdButton>
    </Focusable>
  </ModalRoot>;
}
function openExecutableRecoveryDialog(appId:number,catalogId:string){
  if(!catalogId)return;try{showModalWithFocusReturn(<ExecutableRecoveryModal appId={appId} catalogId={catalogId}/>);}catch(e){console.error('[GameDeck] executable recovery modal',sanitizeFrontendError(e));}
}

