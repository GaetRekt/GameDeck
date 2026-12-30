/** « Dernière partie » in « Activité »: when the game was last played and for how long, the achievements that session
 * unlocked and the screenshots taken during it. Each line only when it is known; the length is the backend's
 * (core/last_session.py), the screenshots are Steam's own list of this console. */
import { useEffect, useState, type ReactNode } from 'react';
import { safeRpc } from '../steamCatalogRpc';
import { steamLanguageLocale } from './steamLanguage';
import { lang, tr } from './i18n';

export type Session = { ended: number; seconds: number; new: number };
const BEFORE = 60, AFTER = 120;   // seconds: a picture taken as the game opens or closes is still that session's

/** Whether a screenshot is of this shortcut: Steam names it by the shortcut's 64-bit game id, or by the last 24 bits of its
 * number. A real Steam game may have those same 24 bits: a picture whose game id is that small number is its own. */
export function shotOfShortcut(shot: any, appId: number): boolean {
  const app = Number(appId) >>> 0, short = Number(shot?.nAppID) >>> 0;
  if (!app) return false;
  let id = 0n; try { id = BigInt(String(shot?.strGameID || '0')); } catch { /* not a number */ }
  if (id > 0xffffffffn) return Number(id >> 32n) === app;
  if (short === app) return true;
  return app >= 0x80000000 && short === (app & 0x00ffffff) && (!id || Number(id) !== short || !steamKnows(short));
}
/** Every screenshot kept on this console, whatever its game. */
async function everyShot(): Promise<any> { const S = (window as any).SteamClient?.Screenshots; return S?.GetAllAppsLocalScreenshots ? S.GetAllAppsLocalScreenshots() : S?.GetAllLocalScreenshots?.(); }
function steamKnows(app: number): boolean { try { return !!(window as any).appStore?.m_mapApps?.has?.(app); } catch { return false; } }
export function shotsOfSession(shots: any, appId: number, session: Session | null): number {
  const list: any[] = shots && typeof shots.length === 'number' ? Array.from(shots) : [];
  if (!session?.ended) return 0;
  const from = session.ended - session.seconds - BEFORE, to = session.ended + AFTER;
  return list.filter((shot) => Number(shot?.nCreated) >= from && Number(shot?.nCreated) <= to && shotOfShortcut(shot, appId)).length;
}

/** « 1 h 12 », « 45 min », « moins d’une minute ». */
export function sessionLength(seconds: number): string {
  const minutes = Math.floor(Math.max(0, seconds) / 60), h = Math.floor(minutes / 60), m = minutes % 60;
  if (!minutes) return tr('moins d’une minute', 'less than a minute');
  return !h ? `${m} min` : !m ? `${h} h` : tr(`${h} h ${String(m).padStart(2, '0')}`, `${h} h ${m} min`);
}
/** « aujourd’hui », « hier », then the day (« 12 décembre »), with its year when it is not this one. */
export function sessionDay(ended: number, now: Date = new Date()): string {
  const day = new Date(ended * 1000), start = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const apart = Math.round((start(now) - start(day)) / 86400000);
  if (apart === 0) return tr('aujourd’hui', 'today');
  if (apart === 1) return tr('hier', 'yesterday');
  try { return day.toLocaleDateString(steamLanguageLocale(lang === 'fr' ? 'french' : 'english'), { day: 'numeric', month: 'long', ...(day.getFullYear() === now.getFullYear() ? {} : { year: 'numeric' }) }); }
  catch { return ''; }
}
const capital = (text: string) => text ? text[0].toUpperCase() + text.slice(1) : '';

/** The lines to show, label and value. `played`: the catalogue's own date of the last start; later than the session kept, the
 * last one was a very short one, whose length was not kept. */
export function sessionLines(session: Session | null, played: number, shots: number, now?: Date): [string, string][] {
  const later = played > (session?.ended || 0) + AFTER, ended = later ? played : session?.ended || 0;
  if (!ended) return [];
  const label = tr('Dernière partie', 'Last played');
  if (later || !session) return [[label, capital(sessionDay(ended, now))]];
  const out: [string, string][] = [[label, [capital(sessionDay(ended, now)), sessionLength(session.seconds)].filter(Boolean).join(' · ')]];
  if (session.new > 0) out.push([session.new > 1 ? tr('Nouveaux succès', 'New achievements') : tr('Nouveau succès', 'New achievement'), String(session.new)]);
  if (shots > 0) out.push([tr('Captures d’écran', 'Screenshots'), String(shots)]);
  return out;
}

export function LastSession({ game, appId, row }: { game: any; appId: number; row: (label: string, value: string) => ReactNode }) {
  const [known, setKnown] = useState<{ session: Session | null; shots: number } | null>(null), played = Number(game?.last_played || 0);
  useEffect(() => {
    let alive = true; setKnown(null);
    if (!played || !game?.id) return () => { alive = false; };
    void (async () => {
      const reply = await safeRpc('get_last_session', game.id), session: Session | null = reply?.ok && reply.session?.ended ? reply.session : null;
      let shots = 0;
      if (session) try { shots = shotsOfSession(await everyShot(), appId, session); } catch { /* no count: no line */ }
      if (alive) setKnown({ session, shots });
    })();
    return () => { alive = false; };
  }, [game?.id, played, appId]);
  // Nothing shown before the answer: the line would otherwise change under the reader
  return <>{known ? sessionLines(known.session, played, known.shots).map(([label, value]) => <div key={label} data-gd-last-session>{row(label, value)}</div>) : null}</>;
}
