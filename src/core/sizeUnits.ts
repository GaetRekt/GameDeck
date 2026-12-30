/** Sizes and speeds written the way Steam writes them in the console's language — « 1,5 Go », « 3,2 Mo/s » in
 * French, « 1.5 GB », « 3.2 MB/s » in English. The French units are never shown in English (« Limited to 5 Mo/s »). This file is
 * the only one that writes the English units; size_units_smoke runs it in both languages. */
export function sizeWriter(french: boolean) {
  const units = french ? ['o', 'Ko', 'Mo', 'Go', 'To'] : ['B', 'KB', 'MB', 'GB', 'TB'];
  const num = (value: number, digits: number) => { const s = value.toFixed(digits); return french ? s.replace('.', ',') : s; };
  return { units, num };
}

/** French when Steam's interface is, as core/i18n reads it — repeated here so that this file has no import at all: the
 * benches that load a screen by hand hand it over as it is. */
const french = (): boolean => {
  const w = globalThis as any;
  try { return String(w.LocalizationManager?.m_rgLocalesToUse?.[0] || w.document?.documentElement?.lang || 'fr').trim().toLowerCase().startsWith('fr'); }
  catch { return true; }
};
const WRITER = sizeWriter(french());
/** o/B, Ko/KB, Mo/MB, Go/GB, To/TB in the console's language. */
export const U = WRITER.units;
/** A number with `digits` decimals, with the console's decimal separator. */
export const num = WRITER.num;

/** A release's size in the console's language: « 13,0 Go », « 915 Mo » in French; « 13.0 GB », « 915 MB » in English.
 * Moved here from steamLikeSourceTransport.ts, which must stay free of imports (NodeNext check). */
export function gib(bytes: any): string {
  const n = Number(bytes || 0);
  if (!Number.isFinite(n) || n <= 0) return '';
  // From 1 000 Go on, in To with one decimal, as Steam writes a drive (« 3,7 To »)
  if (n >= 1000 * 1024 ** 3) return `${num(n / 1024 ** 4, 1)} ${U[4]}`;
  if (n >= 1024 ** 3) return `${num(n / 1024 ** 3, n >= 100 * 1024 ** 3 ? 0 : 1)} ${U[3]}`;
  return `${Math.max(1, Math.round(n / 1024 ** 2))} ${U[2]}`;
}
