/** The language of GameDeck's interface: the one Steam's interface uses — French when Steam is in French, English
 * otherwise. Read once, when the plugin loads; Steam reloads its plugins when its language changes.
 *
 * Steam gives it in `LocalizationManager` (its own page also carries it in `<html lang>`). Outside Steam — the Node
 * benches and the test pages of the repository, whose browser says « en-US » — neither exists and the interface keeps
 * French, the language it was written in: the benches read its French words. No import here, so that a bench which
 * loads a screen by hand can hand this module over as it is. */
const steamLocale = (): string => {
  const w = globalThis as any;
  try {
    return String(w.LocalizationManager?.m_rgLocalesToUse?.[0] || w.document?.documentElement?.lang || 'fr');
  } catch { return 'fr'; }
};

export const isFrench = steamLocale().trim().toLowerCase().startsWith('fr');
export const lang: 'fr' | 'en' = isFrench ? 'fr' : 'en';
/** The names the console's shared charter reads (ui/console.tsx imports `french`, `locale`, `tr` from `../i18n`, the
 * shim src/i18n.ts): the same language, and the locale of dates and numbers — the region Steam's browser gives when it
 * speaks the same language (fr-CA, en-GB…), else France for French and the United States for English. */
export const french = isFrench;
const region = (language: string): string | undefined => {
  try { const n = (globalThis as any).navigator; return [...(n?.languages || []), n?.language].find((l: any) => typeof l === 'string' && l.toLowerCase().startsWith(language + '-')); } catch { return undefined; }
};
export const locale: string = isFrench ? region('fr') || 'fr-FR' : region('en') || 'en-US';
/** French typography where a French text is said — a no-break space inside « » and
 * before « : », a narrow no-break one before « ; ! ? % » — so that a line never breaks between « and its word nor puts « : »
 * at the start of a line. The same rule as the charter's `cxFrenchSpaces` (ui/charter.ts), written again here because this
 * module has no import (the benches hand it over as it is); a test checks both give the same text. English is left as
 * it is; the sources keep plain spaces. */
const NBSP = '\u00a0', NNBSP = '\u202f';
export const frenchSpaces = (text: string): string => String(text)
  .replace(/ +:(?=\s|$)/g, NBSP + ':')
  .replace(/ +([;!?%])/g, NNBSP + '$1')
  .replace(/« +/g, '«' + NBSP)
  .replace(/ +»/g, NBSP + '»');
/** The French text, or its English one: `tr('Découvrir', 'Discover')`. Also takes two React nodes (left as they are). A
 * French string gets French typography (frenchSpaces). */
export const tr = <T,>(fr: T, en: T): T => (isFrench ? (typeof fr === 'string' ? frenchSpaces(fr) as unknown as T : fr) : en);
/** A count as the language writes it — « 35 185 » / « 35,185 » — and the word that goes with it: French keeps the
 * singular for 0 and 1 (« 0 résultat »), English only for 1 (« 0 results », « 1 result »). */
export const count = (n: number) => Number(n || 0).toLocaleString(isFrench ? 'fr-FR' : 'en-US');
export const plural = (n: number, frOne: string, frMany: string, enOne: string, enMany: string) =>
  isFrench ? (Math.abs(Number(n || 0)) > 1 ? frMany : frOne) : (Number(n || 0) === 1 ? enOne : enMany);
export const counted = (n: number, frOne: string, frMany: string, enOne: string, enMany: string) => `${count(n)} ${plural(n, frOne, frMany, enOne, enMany)}`;
/** The screens name their controller hints in French (`actionHint="Voir / continuer"`): shown here in the language of
 * Steam. A hint missing from this list stays as given. */
const HINT_EN: Record<string, string> = {'Valider / ouvrir': 'Select / open', 'Voir / continuer': 'View / continue', 'Annuler': 'Cancel', 'Filtre': 'Filter'};
export const hintText = (text: any) => (typeof text === 'string' && HINT_EN[text] ? tr(text, HINT_EN[text]) : text);
/** A message of the interface is a sentence; its tone is the mark the code puts in front — never written in a
 * translated text, never shown: CxMessage / toneOf (ui/console.tsx) draw it as the charter's icon. Here, beside `tr`, so that
 * any screen can say « done » or « failed » without another import. */
export const SAID_MARKS = ['✓', '✕', '⚠', '⏳'] as const;
const mark = (index: number) => (text: unknown) => `${SAID_MARKS[index]} ${String(text ?? '')}`;
export const said = { ok: mark(0), error: mark(1), warn: mark(2), busy: mark(3) };
/** A version as a player reads it: what a source wrote in the version's place is shown only when it looks
 * like a version — « 1.0.2 », « V 2.51 », « Build 15211 » — never a size (« From 16.8 GB »), a word or a sentence. A build
 * named by its date (« weekly-2026-11-10 ») is said by that date; a long number keeps its first three parts. '' when it is
 * not a version: the caller says when the game was installed instead (installedOnText). Shown with « Version » before it. */
export function versionWords(raw: unknown, fr: boolean = isFrench): string {
  let v = typeof raw === 'number' && Number.isFinite(raw) ? String(raw) : typeof raw === 'string' ? raw : '';
  v = v.replace(/\s+/g, ' ').trim();
  if (!v || v.length > 64 || /\d\s*(?:[kmgt]i?b|[kmgt]o)\b/i.test(v) || /^(?:from|de|dès|à partir)\b/i.test(v)) return '';
  const d = v.match(/(?:^|\D)((?:19|20)\d\d)[-._/](0[1-9]|1[0-2])[-._/](0[1-9]|[12]\d|3[01])(?!\d)/);
  if (d) {
    const when = new Date(Date.UTC(+d[1], +d[2] - 1, +d[3])).toLocaleDateString(fr === isFrench ? locale : fr ? 'fr-FR' : 'en-US', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
    return fr ? `du ${when}` : `from ${when}`;
  }
  // a source's note after the number (« V 447 [43.0.-1.0] », « 1.2 (95163) / interface russe »): the number alone
  v = v.replace(/\s*\[[^\]]*\]$/, '').replace(/\s+\/\s.*$/, '').replace(/^(?:version|ver\.?|build|rev\.?|r|b|v)\s*(?=\d)/i, '');
  if (!/^\d[\w.+-]*(?: ?\((?:build )?\d+\))?$/i.test(v) || v.length > 32) return '';
  const parts = v.split('.');
  return v.length > 16 && parts.length > 3 ? parts.slice(0, 3).join('.') : v;
}
/** « Installé le 3 décembre 2026 » from a stamp in seconds (the library's `installed_at`); '' when it is not known. */
export function installedOnText(at: unknown, fr: boolean = isFrench): string {
  const n = Number(at);
  if (!Number.isFinite(n) || n < 946684800 || n > 4102444800) return '';
  const when = new Date(n * 1000).toLocaleDateString(fr === isFrench ? locale : fr ? 'fr-FR' : 'en-US', { day: 'numeric', month: 'long', year: 'numeric' });
  return fr ? `Installé le ${when}` : `Installed on ${when}`;
}
