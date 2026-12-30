import { tr } from './i18n';
export const NO_LOBBY = tr('Pas de salon ouvert aux amis : dans le jeu, ouvrir une partie multijoueur réservée aux amis. Une partie « publique » marche aussi, mais des inconnus peuvent y entrer.','No lobby open to friends: in the game, open a friends-only multiplayer game. A “public” game works too, but strangers can join it.');

/**
 * Says why nothing can be joined when a game that plays under a borrowed identity holds no lobby Steam shows: the
 * friend who looks at this console then reads what to ask for. Seen on a console: Risk of
 * Rain 2 opens its lobby as « Privé » — nothing is announced, and nothing told the two players why; set to « Amis
 * uniquement », the lobby was announced and joined in one press.
 *
 * The sentence asks for a friends' party first. A game under a borrowed identity shares that identity with every
 * copy that carries the same fix: on a console a « Public » Lethal Company ship received four
 * strangers in six minutes.
 */
export function withoutLobbySaid(activity: any): any {
  const borrowed = activity?.steamIdentity?.borrowed;
  if (!activity || activity.joinability !== 'unknown' || activity.joinReason || !Number.isInteger(borrowed) || borrowed <= 0) return activity;
  return { ...activity, joinReason: noLobby(activity.steamIdentity.store_appid) };
}

/**
 * Where a game opens its friends' lobby, for the games whose way was done with a controller on the two consoles
 *  by the game's own page on Steam's store, as the catalogue knows it. Only what was
 * pressed there is written; every other game keeps the general sentence.
 */
export const WHERE: Record<string, string> = {
  '632360': tr('« Multijoueur », puis régler le salon sur « Amis uniquement » (il s’ouvre en « Privé »)','“Multiplayer”, then set the lobby to “Friends only” (it opens as “Private”)'),   // Risk of Rain 2
  '1966720': tr('« Host », puis « Friends-only » plutôt que « Public »','“Host”, then “Friends-only” rather than “Public”'),                                    // Lethal Company
  '204360': tr('« Jouer avec des amis »','“Play with friends”'),                                                                   // Castle Crashers
  '105600': tr('« Multiplayer », puis « Host & Play »','“Multiplayer”, then “Host & Play”'),                                                     // Terraria
};

export function noLobby(storeAppid?: unknown): string {
  const where = Number.isInteger(storeAppid) && Object.prototype.hasOwnProperty.call(WHERE, String(storeAppid)) ? WHERE[String(storeAppid)] : '';
  return where ? tr(`Pas de salon ouvert aux amis. Dans ce jeu : ${where}.`,`No lobby open to friends. In this game: ${where}.`) : NO_LOBBY;
}
