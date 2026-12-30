import { useState, type ReactNode } from 'react';
import { DialogButton } from '@decky/ui';
import { InstallFold } from './steamLikeInstallFold';
import { InstallPreparationPlan } from './steamLikeInstallPlan';
import { InstallReleaseSummary } from './steamLikeInstallSummary';
import { tr } from './core/i18n';

/** The install window's second step on one screen at 16 px and more,
 * in 1920×1080 as in 1000×562. On the main view: what is installed where (the sizes, the drive and its free space) and
 * what would stop it; one main button, « Installer », in the footer. The rest is folded: « Autres versions et méthodes »
 * (the other releases, the way to download, the drive and the folder) and « Détails techniques » (the release's facts,
 * its source and version label, the full sheet). The jargon lives only in those folds (core/plainWords.ts). */
export function InstallReady({ updateMode, multiSource, backToSources, effectiveSrc, need, recommendedNeed, steamVersion, installedVersion, drive, short, forceChoices, choices, notices, openDetails, folds }:
  { updateMode: boolean; multiSource: boolean; backToSources: () => void; effectiveSrc: any; need: number; recommendedNeed: number; steamVersion: string; installedVersion: string; drive: any; short: boolean; forceChoices: boolean; choices: ReactNode; notices: ReactNode; openDetails: () => void; folds?: [Record<string, boolean>, (next: (now: Record<string, boolean>) => Record<string, boolean>) => void] }) {
  // The folds' state is the window's (B folds an open one before it steps back), else this step's own
  const own = useState<Record<string, boolean>>({}), [open, setOpen] = folds || own;
  const toggle = (id: string) => setOpen((now) => ({ ...now, [id]: !now[id] }));
  const summary = { updateMode, installedVersion, need, recommendedNeed, effectiveSrc, steamVersion };
  return <>
    {!updateMode && <InstallPreparationPlan source={effectiveSrc} downloadBytes={need} drive={drive} short={short} />}
    {notices}
    <InstallReleaseSummary part="warnings" {...summary} />
    <InstallFold id="choices" title={multiSource ? tr('Autres versions et méthodes', 'Other versions and methods') : tr('Méthode et emplacement', 'Method and location')} open={!!open.choices} forced={forceChoices} onToggle={() => toggle('choices')}>
      {multiSource && <DialogButton className="gd-dialog-control gd-install-other-versions" data-gd-other-versions onClick={backToSources}>{tr('Choisir une autre version', 'Choose another version')}</DialogButton>}
      {choices}
    </InstallFold>
    <InstallFold id="technical" title={tr('Détails techniques', 'Technical details')} open={!!open.technical} onToggle={() => toggle('technical')}>
      <div className="gd-preparation-facts" data-gd-technical-facts><InstallReleaseSummary part="facts" {...summary} /></div>
      <InstallReleaseSummary part="notes" {...summary} />
      <DialogButton className="gd-dialog-control gd-install-sheet" aria-label={tr('Voir les détails techniques', 'Show the technical details')} onClick={openDetails}>{tr('Fiche complète de la version', 'Full sheet of the version')}</DialogButton>
    </InstallFold>
  </>;
}
