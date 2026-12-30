import { tr } from './i18n';
/**
 * A game that does not enter the lobby at once is waited for, and asked again, while it runs.
 *
 * Measured on two consoles. Risk of Rain 2 plays its introduction at every start: the lobby handed
 * meanwhile was taken by Steam, GameDeck said « non rejoint » after 36 seconds — and the game entered by itself the
 * moment the introduction was passed, a minute later. Lethal Company on its first start waits on screens of its own:
 * six requests were refused, and one more, once the menu was reached, entered in a second.
 *
 * So after the first requests (lobbyHandover.ts), GameDeck goes on looking at the lobby Steam holds — one field read a
 * second — and hands the lobby again every twenty seconds, for two and a half minutes at most, never once the game
 * has closed. A launch Steam starts instead is cancelled as before. The answer is still « joined » only when Steam
 * holds that very lobby.
 *
 * Only a request Steam could not deliver is made again. Measured with Terraria on both consoles: the
 * request is delivered, the game opens « Select Player » and waits for the player; every request made meanwhile opens
 * that list again — a player creating their character was sent back to it every twenty seconds — and the game enters
 * within a second once the character is chosen, whatever GameDeck had answered. A delivered request is therefore
 * left with the game (`held`), the game is shown when Steam's interface is on another page (a game that was already
 * running waits behind the page the player pressed from), and the refusal says what the game is waiting for.
 *
 * A game that refuses every request sits on a screen of its own (Lethal Company's « LAUNCH MODE », nine requests
 * refused, the tenth entered a second after the screen was passed). The player is
 * in front of the game then, not of the page they pressed from, and nothing told them that passing the screen is all
 * that is left to do: after the first request refused during the wait, GameDeck says it once, in a notification
 * (`stuck`). No key is advised: on that console the screen answered the controller's A after a few seconds, a
 * keyboard's Enter did nothing, and « STEAM + X » opens no keyboard for a controller that does not use Steam Input.
 * What both consoles did see: that screen ignores a controller plugged in after the game started, and answers one
 * that was there before — hence the last sentence.
 */
type Watch = { refused: () => boolean; reset: () => void; remove: () => void };
type Patient = {
  openUrl: (url: string) => boolean; wait: (ms: number) => Promise<unknown>; isActive: () => boolean; lobbyOf: (appid: number) => string;
  stillRuns: () => boolean; backToGame?: (appid: number) => void; watch?: (appid: number) => Watch; showGame?: () => void; stuck?: () => void;
  progress?: (step: 'held' | 'retrying') => void;
  patienceSeconds?: number; againSeconds?: number;
};
type Handed = { joined: boolean; count: number; closed?: boolean; held?: boolean };

export const NOT_TAKEN = tr('Le jeu est lancé mais n’est pas entré dans le salon. S’il est encore sur un écran d’accueil ou de réglages, le passer, puis appuyer de nouveau sur « Rejoindre ».','The game is running but has not entered the lobby. If it is still on a title or settings screen, get past it, then press “Join” again.');
// The notification shows about thirty-five characters of its body: what to do first.
export const STUCK = tr('Passer les écrans de démarrage du jeu : il n’a pas encore pris la demande de salon, et le Catalogue la refait tout seul — inutile d’appuyer de nouveau sur « Rejoindre ». Si un écran ne répond pas à la manette, quitter le jeu et le relancer manette déjà allumée.','Get past the game’s start screens: it has not taken the lobby request yet, and the Catalog asks again by itself — no need to press “Join” again. If a screen does not answer the controller, quit the game and launch it again with the controller already on.');
export const HELD = tr('Le jeu a reçu la demande mais n’est pas encore entré dans le salon : il attend sans doute un choix (personnage, profil, écran d’accueil). Le faire dans le jeu, il entre ensuite seul ; sinon appuyer de nouveau sur « Rejoindre ».','The game received the request but has not entered the lobby yet: it is probably waiting for a choice from you (character, profile, title screen). Make it in the game, it then enters by itself; otherwise press “Join” again.');

/** Shows the running game when Steam's interface is on another page; nothing when the game is already in front. */
export function showGame(win: any = window): void {
  const main = win?.SteamUIStore?.WindowStore?.GamepadUIMainWindowInstance;
  if (main && main.m_history?.location?.pathname !== '/apprunning' && typeof main.NavigateToRunningApp === 'function') main.NavigateToRunningApp();
}

export async function keptAsking(info: { appid: number; lobby: string }, deps: Patient, first: Handed): Promise<Handed> {
  const patience = deps.patienceSeconds ?? 150, again = Math.max(1, deps.againSeconds ?? 20);
  if (first.joined || first.closed || !first.count || patience <= 0) return first;
  const watch = deps.watch?.(info.appid);
  const joined = () => { try { deps.backToGame?.(info.appid); } catch {} return deps.lobbyOf(info.appid) === info.lobby; };
  // Without a way to see what Steam does with a request (no listener), nothing says it was delivered: asked again as before.
  let count = first.count, held = !!watch && first.held === true, asked = false, said = false;
  if (held) deps.progress?.('held');   // the first request reached the game: it waits for the player
  try {
    for (let waited = 1; waited <= patience && deps.isActive(); waited++) {
      await deps.wait(1000);
      if (joined()) return { joined: true, count };
      if (!deps.stillRuns()) return { joined: false, count, closed: true };
      if (waited % again === 0 && waited < patience) {
        if (asked && watch && !watch.refused()) { if (!held) deps.progress?.('held'); held = true; try { deps.showGame?.(); } catch {} }   // the request made twenty seconds ago reached the game
        if (held) continue;
        if (watch && !said && (asked || first.held === false)) { said = true; try { deps.stuck?.(); } catch {} }   // refused again: said once
        watch?.reset(); asked = false;
        if (!deps.isActive() || !deps.openUrl(`steam://joinlobby/${info.appid}/${info.lobby}`)) break;
        count++; asked = true; deps.progress?.('retrying');
      }
    }
    if (asked && watch && !watch.refused()) held = true;
  } finally { try { watch?.remove(); } catch {} }
  return { joined: false, count, held };
}
