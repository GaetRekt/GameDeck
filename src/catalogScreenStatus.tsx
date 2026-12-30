import { SettingSwitch } from './core/settingsControl';
import { U, num } from './core/sizeUnits';
import { localDateTime } from './core/steamLanguage';
import { tr, said } from './core/i18n';
import { repairSteamPresentation, steamPresentationAutoRepairStatus } from './steamCatalogPresentationRepair';
import { presentationRepairWords } from './core/presentationRepairWords';
export function CatalogStatusSection(ctx: any): any {
  const { ButtonItem, FaImage, FaSync, PanelSection, PanelSectionRow, ProgressBar, actionRpc, deliverToast, catalogEnrichActive, catalogEnrichJob, catalogInfo, catalogMetadataActive, catalogMetadataVisible, catalogSyncActive, catalogSyncJob, doCatalogSync, metaJob, openPairing, passiveRpc, persistSetting, refresh, refreshCatalogCache, runAutoMetadata, setCatalogJobs, setMetaJob, setMsg, setSettings, setSyncProgress, settings, shortDuration, syncProgress } = ctx;
  const autoRepair=steamPresentationAutoRepairStatus();
  return (<>
<PanelSection title={tr('État','Status')}>
          <PanelSectionRow>
            <div>
              <b>{catalogInfo.count || 0}</b>{tr(' jeux · ',' games · ')}<b>{catalogInfo.installed || 0}</b>{tr(' installés',' installed')}
              <br />
              <span style={{ fontSize:'var(--gd-fs-meta,13px)', opacity: 0.65 }}>
                {tr('Dernière synchro :','Last sync:')}{' '}
                {localDateTime(catalogInfo.synced_at) || tr('jamais','never')}
              </span>
            </div>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem aria-disabled={(catalogSyncActive || catalogEnrichActive || catalogMetadataActive)||undefined} onClick={(event:any)=>{if(catalogSyncActive || catalogEnrichActive || catalogMetadataActive)return;return ((doCatalogSync) as any)(event);}}>
              <FaSync /> {catalogSyncActive ? tr('Synchronisation en cours…','Syncing…') : tr('Synchroniser maintenant','Sync now')}
            </ButtonItem>
          </PanelSectionRow>
          {catalogSyncActive&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)'}}>{(()=>{
            const sub=String(catalogSyncJob.provider_phase||'');const bd=Number(catalogSyncJob.bytes_done||0),bt=Number(catalogSyncJob.bytes_total||0),idone=Number(catalogSyncJob.items_done||0),itotal=Number(catalogSyncJob.items_total||0);
            const baseDone=Number(catalogSyncJob.done||0),baseTotal=Number(catalogSyncJob.total||0);
            const pct=bt>0?Math.min(100,100*bd/bt):itotal>0?Math.min(100,100*idone/itotal):baseTotal>0?Math.min(100,100*baseDone/baseTotal):0;
            const mib=(n:number)=>num(n/1024/1024,n>=10*1024*1024?1:2);
            const detail=sub==='download'?`${tr('Téléchargement','Downloading')} ${mib(bd)}${bt?` / ${mib(bt)} ${U[2]}`:` ${U[2]}`}`:sub==='parsing'?tr('Lecture du catalogue…','Reading the catalog…'):sub==='parsed'?tr('Catalogue lu','Catalog read'):sub==='normalizing'?`${tr('Normalisation','Normalizing')} ${idone}/${itotal||'?'}`:sub==='projecting'?tr('Projection des versions…','Projecting versions…'):'';
            return <><b>{catalogSyncJob.current||tr('Synchronisation…','Syncing…')}{detail?` · ${detail}`:''}</b><br/><span style={{opacity:.65}}>{baseDone}/{(baseTotal+' '+(baseTotal>1?'sources':'source'))} · {((Number(catalogSyncJob.rows||0))+' '+((Number(catalogSyncJob.rows||0))>1?tr('lignes','rows'):tr('ligne','row')))}</span><ProgressBar nProgress={pct} indeterminate={!(bt>0||itotal>0||baseTotal>0)}/></>;
          })()}</div></PanelSectionRow>}
          <PanelSectionRow>
            <ButtonItem layout="below"
              aria-disabled={(catalogEnrichActive || catalogSyncActive || catalogMetadataActive)||undefined}
              description={tr('Complète les jeux dont le numéro du Magasin Steam est déjà connu','Completes the games whose Steam Store number is already known')}
              onClick={(event:any)=>{if(catalogEnrichActive || catalogSyncActive || catalogMetadataActive)return;return ((async () => {
                setMsg(tr('Lecture des fiches du Magasin Steam…','Reading the Steam Store pages…'));
                const r = await actionRpc('start_catalog_enrich_job', [100], tr('Fiches du Magasin Steam','Steam Store pages'), 10000);
                if(!r?.ok)return setMsg(said.error(r?.error||tr('Échec','Failed')));
                setCatalogJobs((prev:any)=>({...prev,enrich:r.job||prev.enrich||{}}));
                setMsg(r?.already?tr('Lecture du Magasin Steam déjà en cours…','Steam Store reading already running…'):tr('Lecture du Magasin Steam lancée en arrière-plan…','Steam Store reading started in the background…'));
              }) as any)(event);}}
            >
              {catalogEnrichActive?tr('Enrichissement en cours…','Enriching…'):tr('Compléter les jeux reconnus','Complete the recognised games')}
            </ButtonItem>
          </PanelSectionRow>
          {catalogEnrichActive&&<PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)'}}>
            <b>{catalogEnrichJob.current||tr('Métadonnées Steam…','Steam metadata…')}</b>
            <br/><span style={{opacity:.65}}>{Number(catalogEnrichJob.done||0)}/{Number(catalogEnrichJob.total||0)} · {((Number(catalogEnrichJob.enriched||0))+' '+((Number(catalogEnrichJob.enriched||0))>1?tr('enrichis','enriched'):tr('enrichi','enriched')))} · {((Number(catalogEnrichJob.failed||0))+' '+((Number(catalogEnrichJob.failed||0))>1?tr('échecs','failures'):tr('échec','failure')))}</span>
            <ProgressBar nProgress={Number(catalogEnrichJob.total||0)>0?Math.min(100,100*Number(catalogEnrichJob.done||0)/Number(catalogEnrichJob.total||1)):0} indeterminate={!Number(catalogEnrichJob.total||0)}/>
          </div></PanelSectionRow>}
          <PanelSectionRow>
            <ButtonItem layout="below"
              aria-disabled={(catalogMetadataActive || catalogSyncActive || catalogEnrichActive)||undefined}
              description={tr('Associe les titres, les numéros Steam et les images. « Compléter les jeux reconnus » remplit ensuite les fiches.','Matches titles, Steam numbers and images. “Complete the recognised games” then fills the pages.')}
              onClick={(event:any)=>{if(catalogMetadataActive || catalogSyncActive || catalogEnrichActive)return;return ((()=>runAutoMetadata(false)) as any)(event);}}
            >
              <FaImage /> {catalogMetadataActive?tr('Association en cours…','Matching…'):tr('Associer automatiquement titres + images Steam','Match titles + Steam images automatically')}
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below"
              description={settings.steam_web_api_key ? tr('Clé Web API Steam configurée : index officiel Steam utilisé pour les correspondances exactes instantanées','Steam Web API key set: the official Steam index is used for instant exact matches') : tr('Optionnel : une clé Web API Steam (gratuite) rétablit l’index officiel des jeux Steam et évite des milliers de recherches dans le Magasin Steam','Optional: a (free) Steam Web API key brings back the official Steam game index and saves thousands of Steam Store searches')}
              onClick={async()=>{const r=await openPairing('steam_web_api',tr('Clé Web API Steam','Steam Web API key'));if(r?.ok){setMsg(said.ok(tr('Clé Web API Steam enregistrée · index reconstruit au prochain scan','Steam Web API key saved · index rebuilt at the next scan')));setSettings((await passiveRpc('get_settings',[],10000))||settings);}}}
            >
              {tr('Clé Web API Steam : ','Steam Web API key: ')}{settings.steam_web_api_key ? tr('configurée','set') : tr('non configurée','not set')}…
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow><SettingSwitch on={settings.external_metadata!==false} layout="below" description={settings.external_metadata===false ? tr('Désactivé : seuls Steam et SteamGridDB sont utilisés','Off: only Steam and SteamGridDB are used') : (settings.igdb_client_id ? tr('IGDB enrichit les métadonnées des jeux (description, genres, dates, coop/multi, images). Ce n’est pas une source de téléchargement et il n’ajoute pas de jeux au catalogue','IGDB enriches game metadata (description, genres, dates, co-op/multiplayer, images). It is not a download source and adds no games to the catalog') : tr('PCGamingWiki enrichit les métadonnées sans clé. IGDB est un enrichisseur, pas une source de téléchargement : ajouter une app Twitch pour des données plus complètes','PCGamingWiki enriches metadata with no key. IGDB is an enricher, not a download source: add a Twitch app for fuller data'))} onClick={()=>persistSetting({external_metadata:settings.external_metadata===false},said.ok(tr(`Infos hors Steam : ${settings.external_metadata===false?'activées':'désactivées'}`,`Non-Steam info: ${settings.external_metadata===false?'on':'off'}`)))}>{settings.external_metadata===false?tr('Infos des jeux hors Steam','Non-Steam game info'):settings.igdb_client_id?tr('Infos des jeux hors Steam · IGDB','Non-Steam game info · IGDB'):tr('Infos des jeux hors Steam · PCGamingWiki','Non-Steam game info · PCGamingWiki')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr('QR code : Client ID + Client Secret de la MÊME application dans dev.twitch.tv/console › Applications › Manage. « New Secret » invalide l’ancien secret.','QR code: Client ID + Client Secret of the SAME app in dev.twitch.tv/console › Applications › Manage. “New Secret” voids the old secret.')} onClick={async()=>{const r=await openPairing('igdb','IGDB (Twitch)');if(r?.ok){try{setSettings((await passiveRpc('get_settings',[],10000))||settings);}catch{}setMsg(tr('Validation IGDB/Twitch…','Checking IGDB/Twitch…'));const t=await actionRpc('test_external_metadata',[],tr('Vérification IGDB/Twitch','Checking IGDB/Twitch'),20000);const text=t?.ok?said.ok(tr(`IGDB opérationnel · ${t.sample||t.count||'réponse OK'}`,`IGDB working · ${t.sample||t.count||'answer OK'}`)):`✕ ${t?.error||tr('Identifiants IGDB/Twitch refusés','IGDB/Twitch credentials refused')}`;setMsg(text);if(deliverToast)deliverToast(t?.ok?'GameDeck · IGDB OK':tr('Catalogue · IGDB à corriger','Catalog · IGDB needs fixing'),text,!t?.ok);}}}>{tr('Clés IGDB (Twitch) : ','IGDB keys (Twitch): ')}{settings.igdb_client_id ? tr('configurées','set') : tr('non configurées','not set')}…</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr('Essaie vraiment la connexion à IGDB et une recherche. Le résultat apparaît aussi en notification, visible sans faire défiler la page.','Really tries the connection to IGDB and a search. The result also shows as a notification, visible without scrolling the page.')} onClick={async()=>{setMsg(tr('Test des métadonnées externes…','Testing external metadata…'));const r=await actionRpc('test_external_metadata',[],tr('Essai des informations externes','Trying the outside details'),20000);const text=r?.ok?said.ok(tr(`${r.source==='igdb'?'IGDB':'PCGamingWiki'} opérationnel · ${r.sample||r.count||'réponse OK'}`,`${r.source==='igdb'?'IGDB':'PCGamingWiki'} working · ${r.sample||r.count||'answer OK'}`)):`✕ ${r?.error||tr('Test impossible','Test failed')}`;setMsg(text);if(deliverToast)deliverToast(r?.ok?'GameDeck · IGDB OK':tr('Catalogue · IGDB à corriger','Catalog · IGDB needs fixing'),text,!r?.ok);}}>{tr('Tester ','Test ')}{settings.igdb_client_id ? tr('IGDB (connexion et recherche)','IGDB (connection and search)') : 'PCGamingWiki'}</ButtonItem></PanelSectionRow>
          {/* These rows stay mounted after being pressed (inert instead of removed),
              otherwise the controller focus was dropped with them. */}
          <PanelSectionRow><ButtonItem aria-disabled={!settings.igdb_client_id||undefined} onClick={()=>{if(!settings.igdb_client_id)return;return persistSetting({igdb_client_id:'',igdb_client_secret:''},said.ok(tr('Clés IGDB retirées','IGDB keys removed')));}}>{settings.igdb_client_id?tr('Retirer les clés IGDB','Remove the IGDB keys'):tr('Aucune clé IGDB enregistrée','No IGDB key saved')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem aria-disabled={!settings.steam_web_api_key||undefined} onClick={()=>{if(!settings.steam_web_api_key)return;return persistSetting({steam_web_api_key:''},said.ok(tr('Clé Web API Steam retirée','Steam Web API key removed')));}}>{settings.steam_web_api_key?tr('Retirer la clé Web API Steam','Remove the Steam Web API key'):tr('Aucune clé Web API Steam enregistrée','No Steam Web API key saved')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below"
              aria-disabled={(catalogSyncActive || catalogEnrichActive || catalogMetadataActive)||undefined}
              description={tr('Refait aussi les titres déjà examinés ces 7 derniers jours sans résultat (les réponses Steam en cache restent utilisées).','Also redoes titles already checked in the last 7 days with no result (cached Steam answers are still used).')}
              onClick={(event:any)=>{if(catalogSyncActive || catalogEnrichActive || catalogMetadataActive)return;return ((()=>runAutoMetadata(true)) as any)(event);}}
            >
              {catalogMetadataActive?tr('Association en cours…','Matching…'):tr('Tout revérifier','Recheck everything')}
            </ButtonItem>
          </PanelSectionRow>
          {(catalogMetadataVisible && Number(metaJob?.overall_total || metaJob?.total || 0)>0) && (
            <>
              <PanelSectionRow>
                <div style={{fontSize:'var(--gd-fs-meta,13px)',width:'100%'}}>
                  {Number(metaJob.overall_done ?? metaJob.done ?? 0)}/{Number(metaJob.overall_total ?? metaJob.total ?? 0)}{metaJob.resumed?tr(' · repris après rechargement',' · resumed after a reload'):''}{Number(metaJob.skipped_recent||0)>0?tr(` (+${metaJob.skipped_recent} déjà examinés)`,` (+${metaJob.skipped_recent} already checked)`):''} · {metaJob.matched || 0} Steam · {((metaJob.local_matched || 0)+' '+((metaJob.local_matched || 0)>1?tr('exacts locaux','local exact'):tr('exact local','local exact')))} · {metaJob.sgdb_only || 0} SGDB · {((metaJob.external || 0)+' '+((metaJob.external || 0)>1?tr('externes','external'):tr('externe','external')))}{Number(metaJob.external_igdb||0)>0?` [${metaJob.external_igdb} IGDB]`:''}{Number(metaJob.external_pcgw||0)>0?` [${metaJob.external_pcgw} PCGW]`:''} · {metaJob.artwork || 0} artworks · {metaJob.artwork_missing || 0} IMG MISS · {metaJob.review || 0}{tr(' à vérifier · ',' to check · ')}{metaJob.failed || 0}{tr(' sans résultat',' with no result')}
                  <ProgressBar nProgress={Number(metaJob.overall_total ?? metaJob.total ?? 0)>0?Math.min(100,100*Number(metaJob.overall_done ?? metaJob.done ?? 0)/Math.max(1,Number(metaJob.overall_total ?? metaJob.total ?? 1))):0} indeterminate={!Number(metaJob.overall_total ?? metaJob.total ?? 0)}/>
                  {metaJob.failure_reasons&&Object.keys(metaJob.failure_reasons).length>0&&<><br/><span style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.58}}>{tr('Raisons : ','Reasons: ')}{Object.entries(metaJob.failure_reasons).map(([k,v]:any)=>`${k} ${v}`).join(' · ')}</span></>}
                  {metaJob.fast_ready&&<><br/><span style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.72}}>{tr('Phase locale terminée : l’état Installer / Lier / Jouer n’attend plus l’enrichissement réseau. Les images et correspondances ambiguës continuent en arrière-plan.','Local phase done: the Install / Link / Play state no longer waits for the network enrichment. Images and unclear matches go on in the background.')}</span></>}
                  {Number(metaJob.network_total||0)>0&&Number(metaJob.network_done||0)>4&&Number(metaJob.network_started_at||0)>0&&(()=>{const elapsed=Date.now()/1000-Number(metaJob.network_started_at);const rate=Number(metaJob.network_done||0)/Math.max(1,elapsed);const left=Math.max(0,Number(metaJob.network_total||0)-Number(metaJob.network_done||0));return <><br/><span style={{opacity:.6}}>{tr('En arrière-plan · fiches et images : ','In the background · pages and images: ')}{metaJob.network_done}/{metaJob.network_total} · {tr(`reste ~${shortDuration(left/Math.max(.001,rate))}`,`~${shortDuration(left/Math.max(.001,rate))} left`)}</span></>})()}
                  <br/><span style={{opacity:.6}}>{metaJob.phase==='starting' ? tr('Lecture du catalogue…','Reading the catalog…') : metaJob.phase==='rate_limited' ? tr(`Pause demandée par le service · reprise dans ~${metaJob.retry_after || 0}\u00a0s`,`Pause asked by the service · resuming in ~${metaJob.retry_after || 0} s`) : metaJob.phase==='rate_limit_stop' ? tr('Limitation Steam persistante : les correspondances exactes ont déjà été appliquées ; SteamGridDB a continué si configuré. À relancer plus tard pour les cas ambigus du Magasin Steam','Steam keeps rate-limiting: exact matches are already applied; SteamGridDB went on if set up. Try again later for the unclear Steam Store cases') : metaJob.phase==='done' ? tr('Association terminée','Matching done') : metaJob.phase==='interrupted' ? tr('Association interrompue par rechargement · reprise automatique…','Matching interrupted by a reload · resuming automatically…') : metaJob.phase==='cancelled' ? tr('Association interrompue','Matching stopped') : metaJob.phase==='error' ? tr(`Erreur : ${metaJob.error || 'inconnue'}`,`Error: ${metaJob.error || 'unknown'}`) : (metaJob.current || '')}</span>
                  {String(metaJob?.app_index?.source||'').includes('steam-client')&&<><br/><span style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.55}}>{tr(`Index exact local : ${Number(metaJob?.app_index?.apps||0)} ${Number(metaJob?.app_index?.apps||0)>1?'entrées':'entrée'} Steam/client déjà connues · les titres exacts correspondants évitent la recherche dans le Magasin Steam.`,`Local exact index: ${Number(metaJob?.app_index?.apps||0)} Steam/client ${Number(metaJob?.app_index?.apps||0)>1?'entries':'entry'} already known · exact title matches skip the Steam Store search.`)}</span></>}
                  {metaJob?.app_index?.source==='catalog-known'&&!settings.steam_web_api_key&&<><br/><span style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.55}}>{tr('Index exact limité aux numéros Steam déjà connus : le reste passe par la recherche du Magasin Steam. Une clé Web API Steam accélère fortement un premier scan massif.','Exact index limited to the Steam numbers already known: the rest goes through the Steam Store search. A Steam Web API key greatly speeds up a large first scan.')}</span></>}
                  {Array.isArray(metaJob.recent_failures)&&metaJob.recent_failures.length>0&&<div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.58,marginTop:5,wordBreak:'break-word'}}>{tr('Sans correspondance récente : ','Recently unmatched: ')}{metaJob.recent_failures.slice(0,3).map((x:any)=>x.title).join(' · ')}</div>}
                </div>
              </PanelSectionRow>
              {<PanelSectionRow>
                <ButtonItem layout="below"
                  aria-disabled={!['starting','running','rate_limited'].includes(String(metaJob?.phase || ''))||undefined}
                  description={tr('L’association reprend là où elle s’est arrêtée','Matching resumes where it stopped')}
                  onClick={async () => {
                    if(!['starting','running','rate_limited'].includes(String(metaJob?.phase || '')))return;
                    await actionRpc('cancel_catalog_auto_match', [], tr('Arrêt de l’association avec Steam','Stopping the link with Steam'));
                    setMetaJob(await actionRpc('catalog_auto_match_status', [], tr('État de l’association avec Steam','Steam link status')));
                    setMsg(tr('Association Steam interrompue','Steam matching stopped'));
                  }}
                >
                  {['starting','running','rate_limited'].includes(String(metaJob?.phase || ''))?tr('Arrêter l’association','Stop matching'):(String(metaJob?.phase||'')==='done'?tr('Association terminée','Matching done'):tr('Association arrêtée','Matching stopped'))}
                </ButtonItem>
              </PanelSectionRow>}
            </>
          )}
          {autoRepair.pending&&<PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',width:'100%'}}><b>{tr('Migration Steam automatique','Automatic Steam migration')}</b><br/><span style={{opacity:.65}}>{tr('Noms ','Names ')}{autoRepair.names[0]}/{autoRepair.names[1]}{tr(' · jaquettes ',' · covers ')}{autoRepair.covers?.[0]??autoRepair.artworks?.[0]??0}/{autoRepair.covers?.[1]??autoRepair.artworks?.[1]??0}{autoRepair.mode==='portrait-and-landscape'?tr(' · jaquettes portrait et paysage ; fonds/logos chargés uniquement à l’ouverture d’une fiche',' · portrait and landscape covers; backgrounds/logos load only when a game page opens'):''} · {autoRepair.paused?tr('en pause pendant la partie','paused while you play'):autoRepair.retry_in_ms>4000?tr(`Le Catalogue ne répond pas · nouvel essai dans ${Math.round(autoRepair.retry_in_ms/1000)} s`,`The Catalog is not answering · trying again in ${Math.round(autoRepair.retry_in_ms/1000)} s`):tr('reprend seul quand le Catalogue redémarre','resumes on its own when the Catalog starts again')}</span></div></PanelSectionRow>}
          <PanelSectionRow>
            <ButtonItem layout="below"
              aria-disabled={(catalogSyncActive || catalogEnrichActive || catalogMetadataActive)||undefined}
              description={tr('Réapplique les noms et images déjà connus aux raccourcis Steam existants','Reapplies the already known names and images to the existing Steam shortcuts')}
              onClick={(event:any)=>{if(catalogSyncActive || catalogEnrichActive || catalogMetadataActive)return;return ((async () => {
                setMsg(tr('Lecture des raccourcis Steam du Catalogue…','Reading the Catalog’s Steam shortcuts…'));
                const loaded=await actionRpc('get_catalog_steam_projection',[],tr('Lecture des entrées Steam','Reading the Steam entries'),30000);
                if(!Array.isArray(loaded))return setMsg(said.error(tr('Catalogue indisponible','Catalog unavailable')));
                const rows=await refreshCatalogCache(loaded);
                const targets = rows.filter((g: any) => (!g?.stale || !!g?.installed || !!g?.adopted_shortcut || !!g?.steam_native_link) && Number(g.steam_appid || 0) > 0);
                if(!targets.length)return setMsg(said.ok(tr('Aucun raccourci Steam à réappliquer','No Steam shortcut to reapply')));
                const sr = await repairSteamPresentation(targets, (p) => {
                  const label=p.phase==='names'?tr('Noms Steam','Steam names'):tr('Images Steam','Steam images');
                  setSyncProgress(`${label} ${p.done}/${p.total}${p.current?` · ${p.current}`:''}`);
                });
                setSyncProgress('');
                setMsg(presentationRepairWords(sr));
                await refresh();
              }) as any)(event);}}
            >
              <FaImage /> {tr('Réappliquer noms + jaquettes à Steam','Reapply names + covers to Steam')}
            </ButtonItem>
          </PanelSectionRow>
          {syncProgress && <PanelSectionRow><div style={{width:'100%',fontSize:'var(--gd-fs-meta,13px)'}}>{(()=>{const m=String(syncProgress).match(/(\d+)\/(\d+)/);const done=Number(m?.[1]||0),total=Number(m?.[2]||0);const pct=total>0?Math.min(100,100*done/total):0;return <><b>{syncProgress}</b><ProgressBar nProgress={pct} indeterminate={!total}/>{total>0&&<div style={{opacity:.65,marginTop:3}}>{done}/{total} · {pct.toFixed(0)} %</div>}</>;})()}</div></PanelSectionRow>}
        </PanelSection>
  </>);
}
