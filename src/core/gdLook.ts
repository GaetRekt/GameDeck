/* Palettes: GameDeck writes no colour of its own. Its styles read the console's tokens (`--cx-*`): the look
 * the player chose in « Apparence » (a preset, a hue per place, an ink…), put inline on GameDeck's own roots by the shared kit
 * (ui/console.tsx useLook, in ControllerScreen and the install window) and on every Steam window by the kit's shared registry
 * (cxLookJoin, joined at the plugin's load: one tag of custom properties per window). Each token is read with the shared kit's own fallback (ui/palettes.ts, Escales),
 * the same values as ui/console.tsx `cx`, here without React: the style modules the benches load as they are can read them.
 * GameDeck's place is « store » (Catalogue, its sheets, its downloads, the stores of other clients): its hue is Rigel's blue
 * in Escales, whatever the player chose otherwise. */
import { cxAccentTokens } from '../ui/charter';
import { CX_LOOK_DEFAULT, cxLookColours, cxRgb } from '../ui/palettes';

/** The name GameDeck's own look is kept under (when set apart from the console's: the kit's look key, a dot, this name), and GameDeck's
 * place among the console's (ui/palettes.ts CX_PLACES). */
const LOOK = { plugin: 'GameDeck', place: 'store' } as const;
export const GD_LOOK_PLUGIN = LOOK.plugin;
export const GD_PLACE = LOOK.place;
/** GameDeck's settings are the console's place of settings (« system »), as NovaHome's and ConsoleDeck's: chalk in Escales,
 * and the hue the player gives that place in « Apparence ». The Catalogue's own pages keep GameDeck's place. */
export const GD_SETTINGS_PLACE = 'system' as const;

const A = cxAccentTokens(GD_PLACE), B = cxLookColours(CX_LOOK_DEFAULT, GD_PLACE);
/** The console's tokens as GameDeck's styles read them, each with Escales' value in GameDeck's place as its fallback. */
export const gx = {
  ink: A.ink,
  raised: `var(--cx-raised, ${B.raised})`,
  surface: `var(--cx-surface, ${B.surface})`,
  surfaceFocus: A.surfaceFocus,
  line: `var(--cx-line, ${B.line})`,
  text: `var(--cx-text, ${B.text})`,
  dim: `var(--cx-dim, ${B.dim})`,
  accent: A.accent,
  onAccent: A.onAccent,
  place: A.place,
  ok: `var(--cx-ok, ${B.ok})`,
  warn: `var(--cx-warn, ${B.warn})`,
  error: `var(--cx-error, ${B.error})`,
  live: `var(--cx-live, ${B.live})`,
  onLive: `var(--cx-on-live, ${B.onLive})`,
  ring: A.ring,
  ringArt: A.ringArt,
  // the dark behind a picture (its scrims) and the white a QR code needs: the kit's own, open to a theme
  shade: 'var(--cx-shade, #000000)',
  paper: 'var(--cx-paper, #ffffff)',
} as const;

/** A picture GameDeck draws once into Steam's files (a drawn card, a framed cover): a canvas reads no CSS variable and a file
 * cannot follow a later choice, so its colours are values — Escales' home, where Steam shows these pictures (its library). */
export const GD_PICTURE = cxLookColours(CX_LOOK_DEFAULT, 'home');
/** `rgba(r,g,b,a)` of one of those values, for a canvas gradient. */
export const gdPictureRgba = (hex: string, alpha: number): string => {
  const [r, g, b] = (cxRgb(hex) || [0, 0, 0]).map((c) => Math.round(c * 255));
  return `rgba(${r},${g},${b},${alpha})`;
};
