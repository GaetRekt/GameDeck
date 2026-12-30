import { tr } from './i18n';
/**
 * What a lobby join is doing, said to the social plugin while it lasts (agreed with DeckLink).
 *
 * Between « Rejoindre » and the answer (`deck-presence:join-result`), up to three minutes may pass: the game starts,
 * opens its Steam session, is handed the lobby, holds the request while the player picks a character, or refuses it
 * on a screen of its own and is asked again. The friend's sheet showed « Préparation de la jonction… » all along.
 * `deck-presence:join-progress` carries the step, with the request's own nonce and one line of text ready to show.
 * A step is said when it begins, never on a timer; the same step is not said twice in a row, except « retrying ».
 */
export const PRESENCE_JOIN_PROGRESS = 'deck-presence:join-progress';
export type JoinStep = 'starting' | 'session' | 'asked' | 'held' | 'retrying' | 'joined';
export const STEP_TEXT: Record<JoinStep, string> = {
  starting: tr('Lancement du jeu…','Launching the game…'),
  session: tr('Le jeu ouvre sa session en ligne…','The game is opening its online session…'),
  asked: tr('Demande de salon envoyée au jeu…','Lobby request sent to the game…'),
  held: tr('Le jeu a reçu la demande : s’il attend un choix (personnage, profil), le faire dans le jeu','The game received the request: if it is waiting for a choice (character, profile), make it in the game'),
  retrying: tr('Pas encore dans le salon : le Catalogue refait la demande tout seul','Not in the lobby yet: the Catalog asks again by itself'),
  joined: tr('Salon rejoint','Lobby joined'),
};

/** One teller per join request: `tell(step)` sends the event; a step unknown here is not sent. */
export function progressTeller(win: any, nonce: string, isActive: () => boolean = () => true): (step: JoinStep) => void {
  let last = '';
  return (step) => {
    const text = typeof step === 'string' && Object.prototype.hasOwnProperty.call(STEP_TEXT, step) ? STEP_TEXT[step] : '';   // « toString » is no step
    if (!text || !isActive() || (step === last && step !== 'retrying')) return;
    last = step;
    try { win.dispatchEvent(new win.CustomEvent(PRESENCE_JOIN_PROGRESS, { detail: { contract: 1, provider: 'gamedeck', nonce, step, text, at: Date.now() } })); } catch {}
  };
}
