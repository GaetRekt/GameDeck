/** Saves that nothing copies are said once, through the console's notifications
 * (ConsoleDeck keeps them in its history). The backend reads (domains/saves_health.py); this only words it. A problem is
 * said again when it changes (another number of games), not every six hours. */
import { notificationEvent, type NotificationEvent } from './notificationPolicy';
import { tr } from './i18n';

const TTL = 30 * 24 * 60 * 60 * 1000;   // The keys are no-copy, not-covered, ludusavi-missing and ludusavi-refused

export function savesHealthEvents(r: any): NotificationEvent[] {
  const out: NotificationEvent[] = [];
  for (const p of Array.isArray(r?.problems) ? r.problems : []) {
    const count = Math.max(0, Math.floor(Number(p?.count) || 0));
    if (p?.key === 'ludusavi-refused') out.push({ ...notificationEvent('legacy', { title: tr('Sauvegardes des parties', 'Game saves'), severity: 'warning',
      body: tr('L’outil de sauvegarde n’a pas pu recevoir les jeux du Catalogue : sa configuration n’a pas la forme attendue.', 'The save tool could not receive the Catalog games: its configuration is not in the expected shape.') }), persistKey: 'saves-health|ludusavi-refused', persistTtl: TTL });
    else if (p?.key === 'no-copy' && count > 0) out.push({ ...notificationEvent('legacy', { title: tr('Sauvegardes des parties', 'Game saves'), severity: 'warning',
      body: count > 1 ? tr(`${count} jeux installés ont des parties sans aucune copie.`, `${count} installed games have saves with no copy.`)
        : tr(`Les parties de « ${String(p?.titles?.[0] || 'un jeu installé')} » n’ont aucune copie.`, `The saves of “${String(p?.titles?.[0] || 'an installed game')}” have no copy.`) }),
      persistKey: `saves-health|no-copy|${count}`, persistTtl: TTL });
    // A folder Ludusavi does not cover is not « no save yet »; a game with no save yet is no problem.
    else if (p?.key === 'not-covered' && count > 0) out.push({ ...notificationEvent('legacy', { title: tr('Sauvegardes des parties', 'Game saves'), severity: 'warning',
      body: count > 1 ? tr(`${count} jeux installés : dossier des parties non couvert par la sauvegarde.`, `${count} installed games: saves folder not covered by the backup.`)
        : tr(`« ${String(p?.titles?.[0] || 'Un jeu installé')} » : dossier des parties non couvert par la sauvegarde.`, `“${String(p?.titles?.[0] || 'An installed game')}”: saves folder not covered by the backup.`) }),
      persistKey: `saves-health|not-covered|${count}`, persistTtl: TTL });
    else if (p?.key === 'ludusavi-missing' && count > 0) out.push({ ...notificationEvent('legacy', { title: tr('Sauvegardes des parties', 'Game saves'), severity: 'info',
      body: tr('Sauvegarde indisponible : l’outil de sauvegarde n’est pas installé, les parties ne sont copiées que si un dossier est indiqué dans Gérer › Sauvegardes.', 'Saves unavailable: the save tool is not installed; saves are copied only when a folder is set in Manage › Saves.') }),
      persistKey: 'saves-health|ludusavi-missing', persistTtl: TTL });
  }
  return out;
}

/** One voice on the saves. When ConsoleDeck runs, it copies the console's
 * saves at rest and speaks about them: GameDeck hands it what it found through ConsoleDeck's door on Steam's window
 * (`Symbol.for('consoledeck.savesVoice')`, ConsoleDeck 0.26.0, src/savesVoice.ts) and says nothing itself. Without
 * ConsoleDeck — or with a door GameDeck does not know (another version), or one that refuses — GameDeck says it alone. */
export const SAVES_VOICE = Symbol.for('consoledeck.savesVoice');
export function handToConsoleDeck(report: any, scope: any = globalThis): boolean {
  try {
    const voice = scope?.[SAVES_VOICE];
    return !!voice && voice.version === 1 && typeof voice.tell === 'function' && voice.tell(report) === true;
  } catch { return false; }
}

export async function checkSavesHealth(rpc: (name: string, args?: any[], timeoutMs?: number) => Promise<any>, deliver: (e: NotificationEvent) => void, scope: any = globalThis) {
  try {
    const report = await rpc('saves_health', [], 20000);
    if (handToConsoleDeck(report, scope)) return;
    for (const e of savesHealthEvents(report)) deliver(e);
  } catch { /* said at the next check */ }
}
