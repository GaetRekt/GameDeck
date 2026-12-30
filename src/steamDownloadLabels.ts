/**
 * The names Steam itself gives the sections of its Downloads page, in Steam's language.
 *
 * The page was recognised by word lists (French, English, German, Spanish, Portuguese, Italian): in Polish or Japanese
 * the GameDeck block did not find its place. Steam keeps its strings in `LocalizationManager`: the tokens of the
 * language in use, and English ones as fallback. The keys are not guessed here — whatever token has an English text of
 * « Up Next », « Scheduled » or « Completed » under a key that speaks of downloads is a name of those sections, and its
 * text in the language in use is what the page shows. Word lists stay as the last resort (steamDownloadsDetect.ts).
 * Read once per language. No import: the tests run this file with Node.
 */
export const ENGLISH: string[][] = [['Up Next'], ['Scheduled'], ['Completed']];

type Lookup = { get(key: string): unknown } | null;
const lookup = (v: any): Lookup => (!v ? null : typeof v.get === 'function' ? v : typeof v === 'object' ? { get: (k: string) => v[k] } : null);
const entries = (v: any): [string, unknown][] => {
  try { return !v ? [] : typeof v.entries === 'function' && !Array.isArray(v) ? Array.from(v.entries()) as [string, unknown][] : Object.entries(v); } catch { return []; }
};

let cache: { lang: string; groups: string[][] } | null = null;

/** Per section (up next, scheduled, completed): the texts Steam gives it now; empty lists when Steam says nothing. */
export function steamDownloadLabels(w: any = globalThis): string[][] {
  const lm = w?.LocalizationManager;
  const lang = String(lm?.m_rgLocalesToUse?.[0] || '');
  if (cache && cache.lang === lang) return cache.groups;
  const tokens = lookup(lm?.m_mapTokens), english = lm?.m_mapFallbackTokens || lm?.m_mapTokens;
  const groups = ENGLISH.map(() => [] as string[]);
  if (tokens) {
    for (const [key, value] of entries(english)) {
      if (!/download/i.test(String(key))) continue;
      const g = ENGLISH.findIndex((names) => names.includes(String(value ?? '').trim()));
      if (g < 0) continue;
      const shown = String(tokens.get(key) ?? '').trim();
      if (shown && shown.length <= 60 && !groups[g].includes(shown)) groups[g].push(shown);
    }
  }
  cache = { lang, groups };
  return groups;
}

/** Tests only: forget what was read. */
export function resetSteamDownloadLabels() { cache = null; }
