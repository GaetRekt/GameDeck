import { SettingSwitch } from '../core/settingsControl';
import type { ScreenCtx } from '../app';
import {InstallRootField} from '../core/installRootField';
import {SettingsControl as ButtonItem} from '../core/settingsControl';
import {StagingOrphans} from '../core/stagingOrphans';
import {Leftovers} from '../core/leftovers';
import { tr } from '../core/i18n';
import { CxIcon, CxMessage, said } from '../ui/gd';
export function renderStorage(ctx: ScreenCtx): any {
  const { ControllerScreen, PanelSection, PanelSectionRow, actionRpc, bytes, confirmAction, fullscreen, goBack, header, msg, passiveRpc, persistSetting, pickFolder, saveInstallRoot, setMsg, settings, status, storage } = ctx;
return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Stockage','Storage'))}
        <PanelSection>
          {storage.map((s: any) => (
            <PanelSectionRow key={s.path}>
              <ButtonItem layout="below"
                description={s.error?tr(`Indisponible · ${s.error}`,`Unavailable · ${s.error}`):tr(`${bytes(s.free)} libres / ${bytes(s.total)}${s.recommended?' · recommandé':''}${s.migrated?' · disque reconnu à un nouveau point de montage':''}${s.warning?' · '+s.warning:''}`,`${bytes(s.free)} free / ${bytes(s.total)}${s.recommended?' · recommended':''}${s.migrated?' · drive found at a new mount point':''}${s.warning?' · '+s.warning:''}`)}
                disabled={!!s.error}
                onClick={async()=>{await saveInstallRoot(s.path,tr('Stockage enregistré','Storage saved'));}}
              >
                {s.selected?<><CxIcon tone="ok"/> </>:s.recommended?'★ ':''}{s.label||s.path}
              </ButtonItem>
            </PanelSectionRow>
          ))}
          <PanelSectionRow><ButtonItem onClick={async()=>{const v=await pickFolder(settings.install_root||status.home||'/');if(!v)return;await saveInstallRoot(v,tr('Dossier sélectionné','Folder selected'));}}>{tr('Choisir un autre dossier…','Choose another folder…')}</ButtonItem></PanelSectionRow>
          {settings.controller_advanced_manual&&<PanelSectionRow><InstallRootField value={settings.install_root||''} save={saveInstallRoot}/></PanelSectionRow>}
          <StagingOrphans passiveRpc={passiveRpc} actionRpc={actionRpc} confirmAction={confirmAction} bytes={bytes} setMsg={setMsg} Row={PanelSectionRow}/>
        </PanelSection>
        {/* What uninstalled games and abandoned downloads left, one item at a time, after a confirmation (core/leftovers.py). */}
        <PanelSection title={tr('Restes','Leftovers')}>
          <Leftovers passiveRpc={passiveRpc} actionRpc={actionRpc} confirmAction={confirmAction} bytes={bytes} setMsg={setMsg} Row={PanelSectionRow} settings={settings}/>
          <PanelSectionRow><SettingSwitch on={settings.storage_leftovers !== false} layout="below" description={tr('Ce que laissent les jeux désinstallés et les téléchargements abandonnés. Rien n’est supprimé sans confirmation.','What uninstalled games and abandoned downloads leave behind. Nothing is deleted without your confirmation.')} onClick={async()=>{const nv=settings.storage_leftovers===false;await persistSetting({storage_leftovers:nv},said.ok(tr(`Nettoyage des restes : ${nv?'activé':'désactivé'}`,`Leftover cleanup: ${nv?'on':'off'}`)));}}>{tr('Nettoyage des restes dans Stockage','Leftover cleanup in Storage')}</SettingSwitch></PanelSectionRow>
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
}
