/** A sound of Steam's interface without any notification. */
import { CX_STEAM_SOUNDS, type CxSteamSound } from '../ui/charter';
import { steamSoundNumbers, uiAudio } from '../ui/steamInternals';

/** A file of Steam's interface sounds (`deck_ui_achievement_toast`), played by Steam's own playback — the one Audio Loader
 * patches, so the console's pack plays in place of Steam's file; false when that playback is not there. */
export function playUiSound(file: string): boolean {
  try {
    const playback = uiAudio()?.m_AudioPlaybackManager;
    if (playback && typeof playback.PlayAudioURL === 'function') { playback.PlayAudioURL(`/sounds/${file}.wav`); return true; }
  } catch { /* no sound */ }
  return false;
}

/** One of Steam's toast sounds by its name in Steam's own list, the number the charter knows when Steam does not say. */
export const soundNumber = (name: CxSteamSound): number => {
  const n = (steamSoundNumbers() as any)?.[name];
  return typeof n === 'number' ? n : CX_STEAM_SOUNDS[name];
};
