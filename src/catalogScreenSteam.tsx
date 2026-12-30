import { SettingSwitch } from './core/settingsControl';
import { CatalogSteamBulkControls } from './catalogScreenSteamBulk';
import { tr, said } from './core/i18n';
import { downloadsIntegrationWords } from './core/downloadsIntegrationWords';
export function CatalogSteamSection(ctx: any): any {
  const { ButtonItem, FaDownload, PanelSection, PanelSectionRow, TextField, actionRpc, catalogInfo, getSteamDownloadsBridgeStatus, openPairing, persistSetting, pickFile, refreshSgdb, removeGameDeckCollections, setMsg, setSettings, settings, sgdbStatus, status, steamGridDbPluginPresent, syncCollections, testSgdb } = ctx;
  const gshMediaProviders=Object.entries(catalogInfo?.providers||{}).filter(([,v]:any)=>v?.media_service?.schema==='gamesourcehub-media-service-v1'&&v?.media_service?.base_url);
  return (<>
<PanelSection title={tr('Intégration Steam','Steam integration')}>
          <PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',lineHeight:1.45}}><b>{tr('Populations','Counts')}</b>{tr(` · catalogue ${Number(catalogInfo?.count||0)} · projection Steam éligible ${Number(catalogInfo?.steam_eligible||0)} · raccourcis du Catalogue mappés ${Number(catalogInfo?.steam_mapped_shortcuts||0)}`,` · catalog ${Number(catalogInfo?.count||0)} · eligible for Steam ${Number(catalogInfo?.steam_eligible||0)} · mapped Catalog shortcuts ${Number(catalogInfo?.steam_mapped_shortcuts||0)}`)}<br/><span style={{opacity:.68}}>{tr(`Installations enregistrées ${Number(catalogInfo?.installed||0)} · présentes ${Number(catalogInfo?.install_present||0)} · introuvables ${Number(catalogInfo?.install_missing||0)} · adoptées ${Number(catalogInfo?.adopted||0)} · Steam natifs liés ${Number(catalogInfo?.steam_native_linked||0)} · exclus Steam ${Number(catalogInfo?.excluded_steam||0)}.`,`Recorded installs ${Number(catalogInfo?.installed||0)} · present ${Number(catalogInfo?.install_present||0)} · missing ${Number(catalogInfo?.install_missing||0)} · adopted ${Number(catalogInfo?.adopted||0)} · linked native Steam ${Number(catalogInfo?.steam_native_linked||0)} · excluded from Steam ${Number(catalogInfo?.excluded_steam||0)}.`)}</span></div></PanelSectionRow>
          <CatalogSteamBulkControls ctx={ctx} />
          {settings.steam_integrations === false && <PanelSectionRow><div role="note" style={{fontSize:'var(--gd-fs-meta,13px)',lineHeight:1.45}}>{tr('Intégrations dans Steam coupées (Paramètres › Général) : les réglages ci-dessous sont gardés, sans effet tant que l’interrupteur est coupé.','Steam integrations are off (Settings › General): the settings below are kept, with no effect while the switch is off.')}</div></PanelSectionRow>}
          <PanelSectionRow>
            <SettingSwitch on={settings.steam_native_v2 !== false} layout="below"
              description={tr('Recherche Steam + bouton Télécharger avec le Catalogue sur les fiches du Magasin Steam. Appliqué immédiatement.','Steam search + a Download with the Catalog button on Steam Store pages. Applies right away.')}
              onClick={async () => {
                const nv = settings.steam_native_v2 === false;
                await persistSetting({ steam_native_v2: nv }, said.ok(tr(`Recherche et bouton Télécharger dans Steam : ${nv ? 'activé' : 'désactivé'} · appliqué immédiatement`,`Search and Download button in Steam: ${nv ? 'on' : 'off'} · applied right away`)));
              }}
            >
              {tr('Recherche et bouton Télécharger dans Steam','Search and Download button in Steam')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.catalog_details_patch !== false} layout="below"
              description={tr('Ajoute les actions du Catalogue dans les fiches bibliothèque et permet l’adoption des raccourcis non-Steam existants. Appliqué immédiatement (rouvrir la fiche affichée).','Adds Catalog actions to library pages and lets you adopt existing non-Steam shortcuts. Applies right away (reopen the page on screen).')}
              onClick={async () => {
                const nv = settings.catalog_details_patch === false;
                await persistSetting({ catalog_details_patch: nv }, said.ok(tr(`Intégration fiches Steam ${nv ? 'activée' : 'désactivée'} · appliqué immédiatement`,`Steam page integration ${nv ? 'on' : 'off'} · applied right away`)));
              }}
            >
              {tr('Fiches Steam / adoption','Steam pages / adoption')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.steam_collections} layout="below"
              description={tr('Collections « Catalogue », « Catalogue · installés »… — synchronisées par Steam entre appareils','“Catalog”, “Catalog · installed”… collections — synced by Steam across devices')}
              onClick={async () => {
                const nv = !settings.steam_collections;
                if (!(await persistSetting({ steam_collections: nv }))) return;
                if (nv) {
                  const allRows=(await actionRpc('get_catalog_light', [], tr('Lecture du catalogue pour les collections','Reading the catalog for the collections'))) || [];
                  if (!(allRows as any)?.rpc_error) await syncCollections(allRows);
                } else await removeGameDeckCollections();
                setMsg(nv ? tr('Collections du Catalogue créées','Catalog collections created') : tr('Collections du Catalogue supprimées','Catalog collections removed'));
              }}
            >
              {tr('Collections','Collections')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below"
              description={tr('Les images des jeux (jaquette, bannière, logo) viennent d’abord du catalogue en ligne, sinon de leur adresse d’origine.','Game images (cover, banner, logo) come from the online catalog first, else from their original address.')}
              onClick={async()=>{const r=await actionRpc('gamesourcehub_media_status',[],tr('Vérification des images du catalogue en ligne','Checking the online catalog’s images'));setMsg(r?.configured?said.ok(tr(`Images du catalogue en ligne · ${Number(r.services?.length||0)} ${(Number(r.services?.length||0))>1?'services':'service'} · ${Number(r.entries||0)} gardées · ${Number(r.hit||0)} trouvées sur place · ${Number(r.network||0)} téléchargées · ${Number(r.coalesced||0)} regroupées · ${Number(r.stale||0)} à rafraîchir · ${Number(r.error||0)} en erreur`,`Online catalog images · ${Number(r.services?.length||0)} ${(Number(r.services?.length||0))>1?'services':'service'} · ${Number(r.entries||0)} kept · ${Number(r.hit||0)} found here · ${Number(r.network||0)} downloaded · ${Number(r.coalesced||0)} grouped · ${Number(r.stale||0)} to refresh · ${Number(r.error||0)} failed`)):tr('Le catalogue en ligne ne propose pas ses images','The online catalog does not offer its images'));}}
            >
              {tr('Images du catalogue en ligne : ','Online catalog images: ')}{gshMediaProviders.length?tr('proposées','offered'):tr('non proposées','not offered')}
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below"
              description={tr('Jaquette, bannière et logo posés dans Steam','Capsule, hero and logo set in Steam')}
              onClick={async()=>{const nv=settings.catalog_artwork===false;await persistSetting({catalog_artwork:nv},said.ok(tr(`Images dans Steam : ${nv?'activées':'désactivées'}`,`Images in Steam: ${nv?'on':'off'}`)));}}
            >
              {tr('Images dans Steam : ','Images in Steam: ')}{settings.catalog_artwork === false ? tr('désactivées','off') : tr('activées','on')}
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below"
              description={tr('Le plugin SteamGridDB officiel fonctionne sur les raccourcis non-Steam du Catalogue pour les retouches manuelles. Le Catalogue n’accède pas à ses données privées.','The official SteamGridDB plugin works on the Catalog’s non-Steam shortcuts for manual touch-ups. The Catalog doesn’t access its private data.')}
              onClick={() => setMsg(steamGridDbPluginPresent() ? said.ok(tr('Plugin SteamGridDB détecté · ses images se changent depuis le menu du jeu','SteamGridDB plugin found · its images change from the game’s menu')) : tr('Plugin SteamGridDB non détecté','SteamGridDB plugin not found'))}
            >
              SteamGridDB Decky{tr(' : ',': ')}{steamGridDbPluginPresent() ? tr('détecté','found') : tr('non détecté','not found')}
            </ButtonItem>
          </PanelSectionRow>
          {settings.controller_advanced_manual&&<>
          <PanelSectionRow>
            <TextField
              label={tr('Clé SteamGridDB (avancé)','SteamGridDB key (advanced)')}
              value={settings.steamgriddb_api_key || ''}
              onChange={(e:any)=>setSettings({...settings,steamgriddb_api_key:e.target.value})}
            />
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem onClick={async()=>{if(!(await persistSetting({steamgriddb_api_key:settings.steamgriddb_api_key||''},said.ok(tr('Réglage SteamGridDB enregistré','SteamGridDB setting saved')))))return;await refreshSgdb()}}>
              {tr('Enregistrer clé SteamGridDB','Save SteamGridDB key')}
            </ButtonItem>
          </PanelSectionRow>
          </>}
          <PanelSectionRow><SettingSwitch on={settings.steamgriddb_enabled !== false} layout="below" description={tr('Autorise l’enrichissement automatique via SteamGridDB lorsqu’une clé est configurée','Allows automatic enrichment through SteamGridDB when a key is set')} onClick={async()=>{const nv=settings.steamgriddb_enabled===false;await persistSetting({steamgriddb_enabled:nv},said.ok(tr(`SteamGridDB : ${nv?'activé':'désactivé'}`,`SteamGridDB: ${nv?'on':'off'}`)));}}>{tr('SteamGridDB automatique','Automatic SteamGridDB')}</SettingSwitch></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr('Fichier qui contient la clé SteamGridDB','File that holds the SteamGridDB key')} onClick={async()=>{const f=await pickFile(status.home||'/',['txt','json']);if(!f)return;const r=await actionRpc('steamgriddb_import_key_file',[f],tr('Import de la clé SteamGridDB','Importing the SteamGridDB key'));setMsg(r?.ok?said.ok(tr('Clé SteamGridDB importée','SteamGridDB key imported')):said.error(r?.error||tr('Échec','Failed')));if(r?.ok)setSettings((await actionRpc('get_settings',[],tr('Lecture des paramètres','Reading the settings')))||{});await refreshSgdb();}}>{tr('Importer la clé depuis un fichier…','Import the key from a file…')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" description={tr('QR code : coller la clé sur le téléphone (même Wi-Fi)','QR code: paste the key on your phone (same Wi-Fi)')} onClick={async()=>{const r=await openPairing('steamgriddb',tr('Clé SteamGridDB','SteamGridDB key'));if(r?.ok){setMsg(said.ok(tr('Clé SteamGridDB reçue','SteamGridDB key received')));setSettings((await actionRpc('get_settings',[],tr('Lecture des paramètres','Reading the settings')))||{});await refreshSgdb();}}}>{tr('Envoyer la clé depuis mon téléphone…','Send the key from my phone…')}</ButtonItem></PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below" description={tr('Utilisé en repli quand le Magasin Steam ne fournit pas la bonne image','Used instead when the Steam Store doesn’t provide the right image')} onClick={testSgdb}>
              {tr('Essayer la clé SteamGridDB','Try the SteamGridDB key')} {sgdbStatus?.configured ? '✓' : ''}
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below"
              description={tr('Affiche l’état réel de l’intégration : présence dans Steam, page reconnue et emplacement.','Shows the real state of the integration: present in Steam, page recognised and placement.')}
              onClick={() => {
                const d = getSteamDownloadsBridgeStatus();
                setMsg(downloadsIntegrationWords(d));
              }}
            >
              {tr('Diagnostic intégration Téléchargements','Downloads integration diagnostic')}
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.steam_downloads_integration !== false} layout="below"
              description={tr('Montre les transferts du Catalogue dans la page Téléchargements de Steam, sans toucher à la file de Steam.','Shows the Catalog’s transfers in Steam’s Downloads page, without touching Steam’s own queue.')}
              onClick={async () => {
                const nv = settings.steam_downloads_integration === false;
                await persistSetting({ steam_downloads_integration: nv }, said.ok(tr(`Intégration Téléchargements Steam ${nv ? 'activée' : 'désactivée'} · appliqué immédiatement`,`Steam Downloads integration ${nv ? 'on' : 'off'} · applied right away`)));
              }}
            >
              <FaDownload /> {tr('Téléchargements Steam','Steam Downloads')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.steam_tile_badges !== false} layout="below"
              description={tr('Badge source sur les tuiles Steam · appliqué immédiatement','Source badge on Steam tiles · applies right away')}
              onClick={async () => {
                const nv = settings.steam_tile_badges === false;
                await persistSetting({ steam_tile_badges: nv }, said.ok(tr(`Badge tuiles ${nv ? 'activé' : 'désactivé'} · appliqué immédiatement`,`Tile badge ${nv ? 'on' : 'off'} · applied right away`)));
              }}
            >
              {tr('Badges source','Source badges')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.steam_native_tabs} layout="below"
              description={tr('Expérimental : ajoute Catalogue / Installés / sources à la barre d’onglets Steam sans masquer les onglets natifs. Appliqué à la prochaine ouverture de la bibliothèque.','Experimental: adds Catalog / Installed / sources to Steam’s tab bar without hiding the native tabs. Applies the next time the library opens.')}
              onClick={async () => {
                const nv = !settings.steam_native_tabs;
                await persistSetting({ steam_native_tabs: nv }, said.ok(tr(`Onglets natifs ${nv ? 'activés' : 'désactivés'} · appliqué immédiatement`,`Native tabs ${nv ? 'on' : 'off'} · applied right away`)));
              }}
            >
              {tr('Onglets Steam natifs','Native Steam tabs')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.catalog_store_enrichment !== false} layout="below"
              description={tr('Permet de compléter un jeu à la main par son numéro du Magasin Steam, depuis sa fiche','Lets a game be completed by hand from its Steam Store number, on its page')}
              onClick={async()=>{const nv=settings.catalog_store_enrichment===false;await persistSetting({catalog_store_enrichment:nv},said.ok(tr(`Informations du Magasin Steam : ${nv?'activées':'désactivées'}`,`Steam Store information: ${nv?'on':'off'}`)));}}
            >
              {tr('Informations du Magasin Steam','Steam Store information')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.game_players_online !== false} layout="below"
              description={tr('Affiche « N joueurs en ligne » sur la fiche d’un jeu qui a un numéro Steam (compte public de Steam, relu au plus toutes les 10 minutes)','Shows “N players online” on the page of a game that has a Steam number (Steam’s public count, read at most every 10 minutes)')}
              onClick={async()=>{const nv=settings.game_players_online===false;await persistSetting({ game_players_online: nv },said.ok(tr(`Joueurs en ligne : ${nv?'activé':'désactivé'}`,`Players online: ${nv?'on':'off'}`)));}}
            >
              {tr('Joueurs en ligne sur les fiches','Players online on game pages')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.game_trailer === true} layout="below"
              description={tr('Après 3 s sur la fiche d’un jeu, sa bande-annonce remplace l’illustration, sans le son.','After 3 s on a game’s page, its trailer replaces the art, muted.')}
              onClick={async()=>{const nv=settings.game_trailer!==true;await persistSetting({ game_trailer: nv },said.ok(tr(`Bande-annonce : ${nv?'activé':'désactivé'}`,`Trailer: ${nv?'on':'off'}`)));}}
            >
              {tr('Bande-annonce sur les fiches','Trailer on game pages')}
            </SettingSwitch>
          </PanelSectionRow>
          <PanelSectionRow>
            <SettingSwitch on={settings.catalog_show_adult === true} layout="below"
              description={tr('Les jeux que Steam, IGDB ou leur titre disent pour adultes restent hors de la Sélection, de « Tous les jeux » et de la recherche du Catalogue','Games that Steam, IGDB or their title say are for adults stay out of the Catalog’s Selection, “All games” and search')}
              onClick={async()=>{const nv=settings.catalog_show_adult!==true;await persistSetting({ catalog_show_adult: nv },said.ok(tr(`Contenu pour adultes : ${nv?'affiché':'masqué'}`,`Adult content: ${nv?'shown':'hidden'}`)));}}
            >
              {tr('Afficher le contenu pour adultes','Show adult content')}
            </SettingSwitch>
          </PanelSectionRow>
        </PanelSection>
  </>);
}
