import type { ScreenCtx } from '../app';
import { SourcesReturnFocus } from '../core/settingsReturnFocus';
import { openControllerPanel } from '../controllerModals';
import { tr } from '../core/i18n';
import { CxIcon, CxMessage, said } from '../ui/gd';

export function renderSources(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, PanelSection, PanelSectionRow, actionRpc, confirmAction, fullscreen, goBack, header, msg, openSource, openSourceAdd, pickFile, providers, refresh, setMsg, status } = ctx;
return (
    <SourcesReturnFocus from={ctx.lastBackView}>
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header('Sources')}
        <PanelSection title={tr('Configurées','Configured')}>
          {providers.map((p: any) => (
            <PanelSectionRow key={p.id}>
              <ButtonItem layout="below"
                data-gd-source-return={ctx.lastBackView==='source:'+p.id||undefined}
                description={`${p.type==='builtin'?tr('Source intégrée · informations','Built-in source · details'):p.type||'Source'}${p.enabled === false ? tr(' · désactivée',' · disabled') : ''}${p.loaded === false ? tr(' · configuration invalide',' · invalid configuration') : p.healthy === false ? tr(' · erreur',' · error') : p.healthy === true ? ` · ${p.last_count ?? '?'} ${p.last_count==null||p.last_count>1?tr('entrées','entries'):tr('entrée','entry')}` : ''}`}
                onClick={() => p.type !== 'builtin' ? openSource(p) : openControllerPanel(p.name,
                  <div style={{lineHeight:1.5}}>{tr('Cette source fait partie du Catalogue. Sa configuration ne se modifie pas ici. Passer par « Ajouter une source » pour fournir un catalogue ou un dossier personnalisé.','This source is part of the Catalog. Its configuration can’t be changed here. Use “Add a source” to provide a custom catalog or folder.')}</div>)}
              >
                {p.enabled === false ? '○' : p.loaded === false || p.healthy === false ? <CxIcon tone="warn"/> : <CxIcon tone="ok"/>} {p.name}
              </ButtonItem>
            </PanelSectionRow>
          ))}
          <PanelSectionRow>
            <ButtonItem data-gd-source-return={ctx.lastBackView==='source-add'||undefined} onClick={openSourceAdd}>＋ {tr('Ajouter une source','Add a source')}</ButtonItem>
          </PanelSectionRow>
        </PanelSection>
        <PanelSection title={tr('Sauvegarde','Backup')}>
          <PanelSectionRow>
            <ButtonItem layout="below"
              description={tr('~/Games/GameDeck/sources-backup.json (sans identifiants)','~/Games/GameDeck/sources-backup.json (no credentials)')}
              onClick={async () => {
                const r = await actionRpc('export_sources_file', [], tr('Sauvegarde des sources','Backing up the sources'));
                setMsg(r?.ok ? said.ok(`${r.count} ${r.count>1?tr('sources sauvegardées','sources backed up'):tr('source sauvegardée','source backed up')}`) : said.error(r?.error || tr('Échec','Failed')));
              }}
            >
              {tr('Sauvegarder les sources','Back up sources')}
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem
              onClick={async () => {
                if (!await confirmAction(tr('Restaurer les sources','Restore sources'),tr('Remplacer les sources actuelles par la sauvegarde ?','Replace the current sources with the backup?'),tr('Restaurer','Restore'))) return;
                const r = await actionRpc('import_sources_file', [], tr('Restauration des sources','Restoring the sources'));
                setMsg(r?.ok ? said.ok(`${r.count} ${r.count>1?tr('sources restaurées','sources restored'):tr('source restaurée','source restored')}`) : said.error(r?.error || tr('Échec','Failed')));
                await refresh();
              }}
            >
              {tr('Restaurer la sauvegarde','Restore the backup')}
            </ButtonItem>
          </PanelSectionRow>
          <PanelSectionRow>
            <ButtonItem layout="below" description={tr('Choisir une sauvegarde des sources du Catalogue sur un disque ou une clé USB','Pick a backup of the Catalog’s sources on a drive or a USB stick')} onClick={async()=>{const f=await pickFile(status.home||'/',['json']);if(!f)return;if(!await confirmAction(tr('Importer les sources','Import sources'),tr('Remplacer les sources actuelles par le fichier choisi ?','Replace the current sources with the chosen file?'),tr('Importer','Import')))return;const r=await actionRpc('import_sources_path', [f], tr('Import des sources','Importing the sources'));setMsg(r?.ok?said.ok(`${r.count} ${r.count>1?tr('sources restaurées','sources restored'):tr('source restaurée','source restored')}`):said.error(r?.error||tr('Échec','Failed')));if(r?.ok)await refresh();}}>{tr('Importer une sauvegarde…','Import a backup…')}</ButtonItem>
          </PanelSectionRow>
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    </SourcesReturnFocus>
    );
}
