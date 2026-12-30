import { tr } from './i18n';
/** Store sheet install phases. A short transfer can finish between two snapshots, so the
 * label follows install() itself, not the presence of a live transfer row. */
export type InstallPhase = '' | 'install' | 'steam';
export function installPhaseLabel(phase: InstallPhase): string {
  return phase === 'steam' ? tr('Ajout à Steam…','Adding to Steam…') : phase === 'install' ? tr('Installation…','Installing…') : tr('Préparation…','Preparing…');
}
