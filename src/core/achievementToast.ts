/** The end of a GameDeck game says the achievements it unlocked: the achievement's name (up to three), or « N nouveaux
 * succès ». Said once the game is over — the answer to Steam's end-of-app event (`catalog_session_event`) carries them.
 * With Achievement Customizer installed, the toast is Steam's own achievement notification, the way that plugin's test
 * button sends it (1.4.1, `fireTestAchievement`): `NotificationStore.ProcessNotification` with the target of type 5 and a
 * `CClientNotificationAchievement` built by that target's `proto.fromObject`. Steam's internals change without notice: every
 * step is optional, anything missing or throwing falls back to Decky's toast (`notify`, with the achievement's icon).
 * The setting « Notifications » off: nothing is shown, the achievements are kept all the same. */
import { notify, playUiSound } from '../controllerFiles'; import { silencedByTrial } from './trialRun';
import { tr } from './i18n';
import { afterGame } from './gameActivity';
import { loadAchievements } from './gameDeckAchievements';

const ACHIEVEMENT = 5, NEW = 0, CLIENT = 1, FIRST_ID = 20000;
type Shown = { id: string; name: string; description: string; icon: string };
type Say = (title: string, body?: string, opts?: { artwork?: Record<string, unknown> }) => void;
/** ONE sound, the pack's « succès » by Steam's own playback, once per end of game (Steam's own toast plays
 * its own; Decky's is silent). Never `new Audio` of Valve's file. */
export const ACHIEVEMENT_SOUND = 'deck_ui_achievement_toast';
const said: string[] = [];
/** The console's quiet hours (ConsoleDeck's « heure calme », 23 h → 8 h): no sound of GameDeck's then. */
export const QUIET_FROM = 23, QUIET_TO = 8;
export const quietHour = (at: Date = new Date()): boolean => at.getHours() >= QUIET_FROM || at.getHours() < QUIET_TO;
/** ConsoleDeck's word on this moment when it is there (`Symbol.for('consoledeck.quietNow')`: '' rings; 'quiet' for its quiet
 * hours as set, the Rest, « Ne pas déranger » in a game; 'trial' under any trial mark), else GameDeck's own hours. */
export const QUIET_NOW = Symbol.for('consoledeck.quietNow');
export function quietNow(scope: any = globalThis, at: Date = new Date()): boolean {
  try { const ask = scope?.[QUIET_NOW], said = typeof ask === 'function' ? ask() : undefined; if (said === '') return false; if (typeof said === 'string' && said) return true; } catch { /* never an error */ }
  return quietHour(at);
}

export function customizerPresent(scope: any = globalThis): boolean {
  try {
    const plugins = scope.DeckyPluginLoader?.plugins || scope.decky?.plugins || [];
    return Array.isArray(plugins) && plugins.some((p: any) => String(p?.name || '').toLowerCase().replace(/\s/g, '') === 'achievementcustomizer');
  } catch { return false; }
}

/** Steam's own achievement toast; false when an API is missing or refuses. */
export function nativeToast(item: Shown, appid: number, scope: any = globalThis): boolean {
  if (silencedByTrial(undefined, scope)) return true; try {   // A trial run never reaches Steam's tray
    const store = scope.NotificationStore, target = store?.GetNotificationTargets?.()?.[ACHIEVEMENT], fromObject = target?.proto?.fromObject;
    if (typeof store?.ProcessNotification !== 'function' || typeof fromObject !== 'function') return false;
    const now = Math.floor(Date.now() / 1000);
    const data = fromObject.call(target.proto, { achievement_id: item.id, appid, name: item.name, description: item.description,
      image_url: item.icon, achieved: true, rtime_unlocked: now, min_progress: 0, current_progress: 0, max_progress: 0, global_achieved_pct: 0 });
    const id = Number(store.m_nNextTestNotificationID) || FIRST_ID; store.m_nNextTestNotificationID = id + 1;
    store.ProcessNotification({ ...target, fnTray: null }, { notificationID: id, rtCreated: now, eType: ACHIEVEMENT, nToastDurationMS: 0,
      eSource: CLIENT, data, bNewIndicator: true }, NEW);
    return true;
  } catch { return false; }
}

export function achievementToasts(info: any, title: string): Shown[] {
  const fresh: Shown[] = (Array.isArray(info?.new) ? info.new : []).filter((x: any) => x && typeof x.id === 'string')
    .map((x: any) => ({ id: x.id, name: String(x.name || x.id).slice(0, 120), description: String(x.description || '').slice(0, 240), icon: /^https:\/\//.test(String(x.icon || '')) ? String(x.icon) : '' }));
  const count = Math.max(Number(info?.new_count) || 0, fresh.length);
  if (!count) return [];
  if (count <= 3 && fresh.length === count) return fresh;
  return [{ id: '', name: tr(`${count} nouveaux succès`, `${count} new achievements`),
    description: `${title}${title ? ' · ' : ''}${Number(info?.unlocked) || 0}/${Number(info?.total) || 0}`, icon: fresh[0]?.icon || '' }];
}

/** The answer to a game's stop: kept for the interface (`GameDeckAchievements`), then said. Returns whether it toasted. */
export async function sayAchievements(appId: number, reply: any, deps: { say?: Say; scope?: any; load?: typeof loadAchievements; later?: typeof afterGame; sound?: (file: string) => unknown; now?: () => Date } = {}): Promise<boolean> {
  const info = reply?.achievements, appid = Number(info?.appid || appId) >>> 0;
  if (!info || !(appid > 0)) return false;
  const later = deps.later || afterGame, load = deps.load || loadAchievements;
  if (later('gamedeck-achievements-' + appid, () => { void sayAchievements(appId, reply, deps); })) return false;   // another game still runs
  const record = await load(appid);   // names fetched once when the edition had none; the store says it to NovaHome
  const byId = new Map((record?.items || []).map((x) => [x.id, x]));
  const named = { ...info, new: (Array.isArray(info.new) ? info.new : []).map((x: any) => ({ ...x, ...(byId.get(x?.id) ? { name: byId.get(x.id)!.name, description: byId.get(x.id)!.description, icon: byId.get(x.id)!.icon } : {}) })) };
  const toasts = achievementToasts(named, String(record?.title || ''));
  const mark = `${appid}:${info.unlocked}:${info.new_count}`;
  if (!toasts.length || info.toast === false || said.includes(mark)) return false;
  said.push(mark); if (said.length > 32) said.shift();
  const scope = deps.scope || globalThis, say = deps.say || notify, native = customizerPresent(scope);
  if (silencedByTrial(undefined, scope)) return false;   // a trial (GameDeckTrial): kept, never said nor sounded
  // quiet: never Steam's own notification (it plays Steam's sound at any hour), Decky's silent toast instead
  const quiet = quietNow(scope, deps.now ? deps.now() : new Date());
  let silent = 0;
  for (const item of toasts) {
    if (native && !quiet && nativeToast(item, appid, scope)) continue;
    try { say(item.name, item.description || tr('Succès débloqué', 'Achievement unlocked'), { artwork: item.icon ? { icon: item.icon } : undefined }); silent++; } catch { /* a toast is never worth an error */ }
  }
  const play = deps.sound || (typeof playUiSound === 'function' ? playUiSound : null);
  if (silent && !quiet) try { play?.(ACHIEVEMENT_SOUND); } catch { /* no sound is never an error */ }
  return true;
}
