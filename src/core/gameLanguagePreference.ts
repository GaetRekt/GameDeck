import { tr } from './i18n';
/** Preferred language of installed games: the short list a controller can cycle through. Ids are Steam API names. */
export const GAME_LANGUAGES: Array<[string, string]> = [
  ['', tr('Aucune préférence','No preference')], ['french', 'Français'], ['english', 'English'], ['german', 'Deutsch'], ['spanish', 'Español'], ['italian', 'Italiano'],
  ['portuguese', 'Português'], ['brazilian', 'Português (Brasil)'], ['russian', 'Русский'], ['polish', 'Polski'], ['japanese', '日本語'],
  ['koreana', '한국어'], ['schinese', '简体中文'],
];
export function gameLanguageName(id: unknown): string {
  return (GAME_LANGUAGES.find(([key]) => key === String(id || '')) || GAME_LANGUAGES[0])[1];
}
/** The entry after the current one; an unknown stored value restarts at « Aucune préférence ». */
export function nextGameLanguage(id: unknown): string {
  const at = GAME_LANGUAGES.findIndex(([key]) => key === String(id || ''));
  return GAME_LANGUAGES[(at + 1) % GAME_LANGUAGES.length][0];
}
