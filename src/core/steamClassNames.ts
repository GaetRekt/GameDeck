/** Steam's class names GameDeck reads, on both of Steam's clients.
 *
 * DFL's static table first (`playSectionClasses.Container`… — keyed tables of the webpack client under Decky 3.3.1, DFL 5's
 * table frozen by CLSTAMP under Decky 4), then the shared module's alias for this client (`steamClass`, ui/steamInternals),
 * else ''. A caller passes the table it imported from `@decky/ui`, so this file imports nothing but the shared module. */
import { steamClass } from '../ui/steamInternals';

/** Readable names (DeckThemes' form) for the classes GameDeck needs; every one has its aliases in STEAM_CLASS_ALIASES. */
export const GD_STEAM_CLASSES = {
  playSection: 'appdetailsplaysection_Container',
  playStyler: 'basicappdetailssectionstyler_PlaySection',
  innerContainer: 'appdetails_InnerContainer',
  svgTitle: 'sharedappdetailsheader_SVGTitle',
  titleLogo: 'sharedappdetailsheader_TitleLogo',
  topCapsule: 'sharedappdetailsheader_TopCapsule',
  sectionTitle: 'quickaccesscontrols_PanelSectionTitle',
} as const;

const plain = (v: unknown): string => (typeof v === 'string' && /^[\w-]+$/.test(v) ? v : '');

/** `table[key]` when DFL gives it, else Steam's class under its readable `alias` on this client, else ''. Never throws. */
export function steamClassOf(table: unknown, key: string, alias: string, doc?: any): string {
  try { const v = plain((table as any)?.[key]); if (v) return v; } catch { /* below */ }
  try { return plain(steamClass(alias, doc)); } catch { return ''; }
}
