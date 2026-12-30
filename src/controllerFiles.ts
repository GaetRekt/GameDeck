import { U, num } from './core/sizeUnits';
import { FileSelectionType, openFilePicker, toaster } from '@decky/api';
import { sanitizeFrontendError } from './core/frontendError';
import { createElement } from 'react';
import { beginSettingsModalReturn } from './core/settingsModalReturn';
import { markFocus, focusReturner } from './core/focusReturn';
import { NotificationLogo } from './core/notificationLogo';
import { notificationImages } from './core/notificationArtwork';
import { novaSend } from './core/novaNotify';
import { silencedByTrial } from './core/trialRun';
import { cxSoundOf } from './ui/charter';
import { playUiSound, soundNumber } from './core/uiSound';
export { playUiSound };

export async function pickFolder(startPath = '/'): Promise<string> {
  const finish = beginSettingsModalReturn(markFocus()?.el), restore = focusReturner();
  try {
    const r: any = await openFilePicker(FileSelectionType.FOLDER, startPath || '/', false, true);
    return String(r?.realpath || r?.path || '');
  } catch {
    return '';
  } finally { finish(); restore(); }
}

export async function pickFile(startPath = '/', extensions?: string[]): Promise<string> {
  const finish = beginSettingsModalReturn(markFocus()?.el), restore = focusReturner();
  try {
    // Folders listed too (includeFolders) — without them the picker showed an empty home folder and no way down to
    // a USB stick or Downloads. FILE mode still only accepts a file as the choice.
    const r: any = await openFilePicker(
      FileSelectionType.FILE,
      startPath || '/',
      true,
      true,
      undefined,
      extensions,
    );
    return String(r?.realpath || r?.path || '');
  } catch {
    return '';
  } finally { finish(); restore(); }
}

export function notify(title: string, body = '', opts: { critical?: boolean; silent?: boolean; artwork?: Record<string, unknown>; level?: 'info' | 'action' | 'error' } = {}) {
  if (silencedByTrial()) return;   // A trial run never toasts, not even in Steam's tray
  // ConsoleDeck there, the console's one queue draws it (core/novaNotify.ts: one at a time, its place, its
  // « Ne pas déranger »); a failure is urgent. A silent one stays in Steam's list only, as before.
  if (!opts.silent && novaSend({ source: 'GameDeck', title, body, urgent: !!opts.critical, level: opts.level || (opts.critical ? 'error' : 'info'), logo: createElement(NotificationLogo, { artwork: opts.artwork }),
    image: notificationImages(opts.artwork)[0], key: `gamedeck:${title}\n${body}` })) return;
  // Alone, by the charter's level — information silent, action the short sound, error its own file (Steam's playback)
  const sound = opts.silent ? { playSound: false } as ReturnType<typeof cxSoundOf> : cxSoundOf(opts.level || (opts.critical ? 'error' : 'info'));
  try {
    toaster.toast({
      title,
      body,
      logo: createElement(NotificationLogo, { artwork: opts.artwork }),
      critical: !!opts.critical,
      playSound: sound.playSound,
      ...(sound.playSound && sound.sound ? { sound: soundNumber(sound.sound) } : {}),
      showToast: !opts.silent,
      showNewIndicator: true,
    } as any);
    if (sound.file) playUiSound(sound.file);
  } catch (e) {
    console.warn('[GameDeck] toaster', sanitizeFrontendError(e));
  }
}

export function bytes(n: number) {
  const v = Number(n || 0);
  if (!Number.isFinite(v) || v <= 0) return `0 ${U[3]}`;
  const units = U;
  let x = v;
  let i = 0;
  while (x >= 1024 && i < units.length - 1) {
    x /= 1024;
    i++;
  }
  return `${num(x, x >= 100 ? 0 : x >= 10 ? 1 : 2)} ${units[i]}`;
}
