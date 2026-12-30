/** The name a Steam shortcut of the Catalogue shows — the game's title without the separator a source
 * left at its end when it cut the title (« Borderlands: The Pre-Sequel – » is « Borderlands: The Pre-Sequel »), as the
 * backend writes it (gamedeck/core/steam.py `clean_title`). That orphan separator only — never a « + » (« N++ »,
 * « Pac-Man Museum+ ») nor a dash glued to a word (« Machina of the Planet Tree -Unity Unions- »). No import: a bench hands it
 * over as it is. */
export function shortcutName(title: unknown): string {
  const text = String(title ?? '').replace(/[\u0000-\u001f\u007f]+/g, ' ').trim().slice(0, 200).replace(/(?:[\s,;:|·/]|(?<!\S)[-–—]+)+$/u, '');
  return text || 'Game';
}

/** A name an earlier version cut, given back (src/steamNameRestore.ts). */
const SIGNS = /^[\s+\-–—:·|,;/]+$/u;

/** The whole name for a shortcut Steam shows as `shown` when the Catalogue names it `title`, '' when it is not a cut one. */
export function restoredName(shown: unknown, title: unknown): string {
  const now = String(shown ?? ''), want = shortcutName(title);
  if (!now.trim() || !title || want === now || !want.startsWith(now)) return '';
  return SIGNS.test(want.slice(now.length)) ? want : '';
}
