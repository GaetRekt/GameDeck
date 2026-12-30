// Steam-like UI public facade. Heavy dialogs and pure metadata helpers live in focused modules.
import { readableSourceName as readableSourceNameImpl } from './steamLikeMetadata';
export {
  compareReleaseVersions, gib, sourceTransport, transportLabel, sourceDateLabel, sourceSeeders,
  sourceLanguageLabel, sourceFeatureLabels, sourceCapabilityBadges,
  editionLabel, sourceFactRows, sourceMethodTitle, steamPhase,
} from './steamLikeMetadata';
export {
  sourceUsesLibraryRoot, takeInstallDialogError, openInstallDialog, openUpdateReleaseDialog,
} from './steamLikeInstall';
export type { ManageItem } from './steamLikeManage';
export { openDrivePicker, showManageMenu, openSavesDialog } from './steamLikeManage';

// Historical cross-module contract: keep a concrete exported function in the public facade.
export function readableSourceName(s: any): string {
  return readableSourceNameImpl(s);
}
