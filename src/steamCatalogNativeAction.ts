import { Navigation } from '@decky/ui';
import { steamPhase } from './steamLikeVersion';
import { tr } from './core/i18n';

export type NativePrimaryAction = { label: string; run: () => void };

/** Open Steam's Downloads page, where GameDeck renders its transfers. */
export function openGameDeckDownloads() {
  try { Navigation.Navigate('/downloads'); } catch { /* route unavailable: the panel below stays usable */ }
}

/**
 * What Steam's own primary button means for a GameDeck game that is not installed.
 * Before a transfer it is "Installer"; during a transfer it shows the transfer state
 * (never "Jouer": the game is not installed yet) and opens Downloads, or runs the next
 * install step when the transfer waits for one. Percentages are whole numbers so the
 * native label changes at most once per percent.
 */
export function nativePrimaryAction(
  transfer: any,
  progress: number,
  handlers: { install: () => any; continueInstall: () => any; finalizeInstall: () => any; pauseTransfer?: () => any; resumeTransfer?: () => any },
): NativePrimaryAction {
  if (!transfer) return { label: tr('Installer','Install'), run: () => { void handlers.install(); } };
  const status = String(transfer?.status || '');
  if (status === 'ready' || status === 'needs-selection') return { label: transfer?.error || Number(transfer?.room_need) > 0 ? tr('Réessayer l’installation','Retry the install') : tr('Continuer l’installation','Continue the install'), run: () => { void handlers.continueInstall(); } };
  if (status === 'awaiting-finalize') return { label: tr('Finaliser l’installation','Finalize the install'), run: () => { void handlers.finalizeInstall(); } };
  if (status === 'installer-launched') return { label: tr('Installateur lancé','Installer started'), run: openGameDeckDownloads };
  const pct = Math.max(0, Math.min(100, Math.floor(Number(progress) || 0)));
  // For an uninstalled torrent, Steam's own primary button is the single transfer
  // action. Do not duplicate Pause/Reprendre in a second GameDeck button beside it.
  if (status === 'paused' && handlers.resumeTransfer)
    return { label: tr(`Reprendre · ${pct} %`,`Resume · ${pct}%`), run: () => { void handlers.resumeTransfer?.(); } };
  if (['queued','downloading'].includes(status) && handlers.pauseTransfer)
    return { label: tr(`Pause · ${pct} %`,`Pause · ${pct}%`), run: () => { void handlers.pauseTransfer?.(); } };
  // A failed install/download must stay actionable on the same native Steam focus
  // node. An earlier version rendered "Erreur de téléchargement" but A only opened Downloads,
  // leaving an uninstalled game with no retry action on its own sheet.
  if (['error','failed','torrent-error'].includes(status))
    return { label: tr('Réessayer','Retry'), run: () => { void handlers.install(); } };
  const raw = steamPhase(transfer).label.replace(/^(Mise à jour|Update) · /, '');
  const phase = raw.charAt(0).toUpperCase() + raw.slice(1);
  return { label: `${phase} · ${pct}${tr(' %','%')}`, run: openGameDeckDownloads };
}
