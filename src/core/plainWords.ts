/** The words a player does not need on an everyday screen.
 * They stay true and reachable under « Détails techniques »; a main screen never shows them. A test of the
 * install window renders it and refuses them; `plainOrEmpty` keeps a declared edition
 * (« Deluxe Edition ») and drops a release name (« … - FitGirl Repack », « Build 15520223 »). */
export const JARGON = /\b(?:fitgirl|dodi|elamigos|steamrip|gog-?games|kaos|repack|build[\s._-]*\d+|appid|index gamesource|gamesourcehub|pr[ée]fixe|sha-?256|payload|torrent|magnet|on\/off)\b/i;
const SWITCH = /\b(?:ON|OFF)\b/;   // the capitals of a switch, not « on » in a sentence
export const hasJargon = (text: unknown) => { const value = String(text ?? ''); return JARGON.test(value) || SWITCH.test(value); };
export const plainOrEmpty = (text: unknown) => { const value = String(text ?? '').trim(); return value && !hasJargon(value) ? value : ''; };
