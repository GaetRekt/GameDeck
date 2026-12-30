/** The Catalogue's rail and its styles: with the screens, loaded the first time one opens. */
import { quickAccessControlsClasses } from '@decky/ui';
import { GD_STEAM_CLASSES, steamClassOf } from './steamClassNames';
import { FaCompass, FaStore, FaDownload, FaGamepad } from 'react-icons/fa';
import { STORE_TABS, storeTabIndex } from './storeNavigation';
import { StoreTheme } from './storeTheme';
import { tr } from './i18n';
import { CxRail } from '../ui/gd';
import { gx } from './gdLook';
import { watchRailWords } from './railWords';
import { PAGE, RAIL, TOP } from '../shared/storeLayout';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';

/** Scope every rule to GameDeck-owned elements; native buttons/focus/fonts inherit
 * Steam and CSS Loader themes. --gamedeck-* are optional user overrides.
 * What its rules are for (said here: a note inside the text would be shipped with it):
 * - A tile's focus is its cover's: 4 % larger from its foot, the ring outside it; the words under it do not move.
 * - A way to have a game (a sheet's cell): quiet at rest, the accent whole under the focus, its words then all in the ink written over it.
 * - One accent fill on the sheet — the main button's. Another button in focus wears the ring on a lighter ground (charter § 3), never a second fill beside it.
 * - The main button at rest is the full accent pill without a ring; focused, the same pill with the light ring (an accent ring does not show around the accent) and a slight growth; while a neighbour of its row has the focus, it steps back to the dimmed accent, so that the one full button of the row is the focused one.
 * - A <small> in a button fell to 15 px (0.83 × 18)
 * - Without a theme Steam's white fill; the charter's line focus is the accent
 * - The rail is the console's own (CxRail): its lines, their focus and the open rubric's mark come from the shared kit.
 * - Without a theme, Steam's buttons in the Catalogue (« Explorer les jeux », « Actualiser les clients », the clients' cards, « Détails techniques », « Vérifier le raccourci », « Retirer »…) took Steam's white at the focus. The focus is the console's: the look's accent (--cx-accent, Escales' blue in GameDeck's place by default), with the ink written over it.
 * - The Catalogue's buttons are the kit's (CxButton: outline, the accent's fill under the focus, its colours from the kit's tokens). Only their geometry is the Catalogue's, where a button fills a cell of a grid or is an icon alone.
 * - The Selection's lower page: its buttons are all the same, what they count beside their words.
 * - A rail's line of one long word (« Téléchargements ») keeps it whole at the largest text: its size is capped here, and a word
 *   still too wide (a wider font than the theme's) is written smaller by fitRailWords; the head's « Catalogue » by the kit. */
export const STORE_CSS = `
[data-gd-store-shell]{--gd-accent:${gx.accent};--gd-base:${gx.ink};--gd-panel:color-mix(in srgb,${gx.text} 12%,${gx.ink});min-height:100vh;color:var(--gamedeck-color,${gx.text});background:var(--gamedeck-background,transparent)}
[data-gd-store-shell][data-gd-palette=dark]{--gd-base:color-mix(in srgb,${gx.text} 5%,${gx.ink});--gd-panel:color-mix(in srgb,${gx.text} 12%,${gx.ink})}
[data-gd-store-nav]{margin-bottom:20px;padding-bottom:14px}
[data-gd-store-nav] [data-gd-grid]{max-width:920px}
[data-gd-tile-cover]{transition:transform calc(.12s * var(--cx-motion,1)) ease,box-shadow calc(.12s * var(--cx-motion,1)) ease}
.gpfocus>[data-gd-tile-cover],:focus-visible>[data-gd-tile-cover]{transform:scale(1.04);box-shadow:${gx.ringArt}}
[data-gd-store-tile],[data-gd-store-shelf-more],[data-gd-cell]{outline:none}
[data-gd-cell]{background:${gx.raised};color:${gx.text};transition:background-color calc(.12s * var(--cx-motion,1)) ease}
[data-gd-cell-dim]{color:${gx.dim}}
[data-gd-cell].gpfocus,[data-gd-cell]:focus-visible{background:${gx.accent};color:${gx.onAccent};box-shadow:${gx.ringArt}}
[data-gd-cell].gpfocus [data-gd-cell-dim],[data-gd-cell]:focus-visible [data-gd-cell-dim]{color:inherit}
[data-gd-cell][aria-disabled=true]:not(.gpfocus){opacity:.8}
@keyframes gd-stage-in{from{opacity:0}to{opacity:1}}
[data-gd-store-fact].gpfocus{box-shadow:${gx.ring};outline:none}
[data-gd-store-fact]{scroll-margin:40px;border:1px solid color-mix(in srgb,currentColor 12%,transparent);background:var(--gamedeck-surface,color-mix(in srgb,var(--gd-panel) 25%,transparent))}
[data-gd-game-page]{width:100%;min-width:0}
[data-gd-game-banner]{position:relative;overflow:hidden;border-radius:16px;background:color-mix(in srgb,${gx.text} 14%,${gx.ink});color:${gx.text};isolation:isolate}
[data-gd-game-backdrop]{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.5;z-index:-1}
[data-gd-game-heading]{display:flex;gap:24px;align-items:end;padding:26px;background:linear-gradient(0deg,color-mix(in srgb,${gx.shade} 73%,transparent),transparent);min-height:210px}
[data-gd-game-heading] h1{font-size:clamp(24px,3vw,40px);line-height:1.12;margin:8px 0;overflow-wrap:break-word}
[data-gd-game-heading] p{margin:8px 0 0;opacity:.85;font-size:${FS_META}}
[data-gd-game-actions]{max-width:780px;margin:18px 0 24px;padding:14px;border-radius:12px;background:var(--gamedeck-surface,color-mix(in srgb,var(--gd-panel) 42%,transparent));border:1px solid color-mix(in srgb,currentColor 10%,transparent)}
[data-gd-game-actions] button{min-height:46px}
[data-gd-game-actions] button.gpfocus:not(.gd-primary-install){background:${gx.surfaceFocus}!important;color:${gx.text}!important;box-shadow:${gx.ring}!important}
[data-gd-game-actions] button.gd-primary-install.gpfocus{box-shadow:${gx.ringArt}!important;transform:scale(1.04)!important}
[data-gd-game-actions]:has(button.gpfocus:not(.gd-primary-install)) button.gd-primary-install{background:color-mix(in srgb,${gx.accent} 22%,${gx.ink})!important;color:${gx.accent}!important}
[data-gd-store-layout] button small{font-size:${FS_META}}[data-gd-game-actions] button.gd-primary-install{background:${gx.accent}!important;color:${gx.onAccent}!important;font-weight:700;box-shadow:none;transition:transform calc(.12s * var(--cx-motion,1)),background-color calc(.12s * var(--cx-motion,1))}
[data-gd-game-sheet="kit"] [data-gd-game-actions]{max-width:780px;margin:24px 0 8px;padding:0;border:0;border-radius:0;background:none}
[data-gd-game-sheet="kit"] [data-gd-store-fact]{border:0;background:none;scroll-margin:24px}
[data-gd-game-sheet="kit"] [data-gd-store-fact="description"]{font-size:var(--gd-fs-body, calc(18px * var(--cx-text-scale, 1)));line-height:1.55}
@media(max-width:900px){[data-gd-game-heading]{padding:18px;gap:16px;min-height:170px}}
[data-gd-store-layout]{display:grid;grid-template-columns:${RAIL}px minmax(0,1fr);min-height:100vh;padding:0;gap:0;box-sizing:border-box;background:${gx.ink}}
[data-gd-store-sidebar]{min-width:0;display:flex;flex-direction:column;box-sizing:border-box;padding:18px 16px 0 24px;margin-top:calc(var(--gd-steam-header-height,${TOP}px) + env(safe-area-inset-top,0px));border-right:1px solid color-mix(in srgb,currentColor 10%,transparent)}
[data-gd-store-main]{min-width:0;box-sizing:border-box;padding-top:calc(var(--gd-steam-header-height,${TOP}px) + env(safe-area-inset-top,0px))}
[data-gd-store-main]>[data-gd-installed-moment]{margin:16px ${PAGE}px 0}
[data-gd-store-search] input{width:100%;box-sizing:border-box;min-height:48px;padding:10px 20px 10px 52px!important;border:1px solid ${gx.line}!important;border-radius:999px!important;background:${gx.surface}!important;color:${gx.text}!important;font:inherit;font-size:var(--gd-fs-body, clamp(16px, calc(100vh * 18 / 844), 18px))!important}
[data-gd-store-search] input::placeholder{color:${gx.dim};opacity:1;font-style:normal}
[data-gd-store-search] input:focus{border-color:${gx.accent}!important;background:${gx.surfaceFocus}!important}
[data-gd-store-chosen]{color:${gx.accent}}[data-gd-store-sorted]{color:${gx.dim}}
.gpfocus [data-gd-store-chosen],.gpfocus [data-gd-store-sorted],:focus-visible [data-gd-store-chosen],:focus-visible [data-gd-store-sorted]{color:inherit}
[data-gd-store-page]{min-width:0}
[data-gd-store-local-status]{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 14px;margin:12px 0 20px;border:1px solid color-mix(in srgb,currentColor 12%,transparent);border-radius:9px;font-size:${FS_META}}
[data-gd-store-home-actions]{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0 18px}
[data-gd-store-home-actions] button{min-width:0;min-height:32px;font-size:var(--gd-fs-body, calc(18px * var(--cx-text-scale, 1)));padding:6px 10px}
[data-gd-store-tile]>[data-pp-lib-badge],[data-gd-tile-cover]>[data-pp-lib-badge]{display:none!important}
[data-gd-store-collection] button{min-width:0;height:100%;min-height:64px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center!important;white-space:normal;overflow:hidden;line-height:1.25;font-size:${FS_META};padding:8px 12px}
[data-gd-store-collection] button small{margin-top:3px;line-height:1.3;text-align:center!important;overflow-wrap:break-word}
[data-gd-store-collection] [data-gd-store-collection-off]{height:100%;min-height:64px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;padding:8px 12px;opacity:.5;font-size:${FS_META};border:1px dashed color-mix(in srgb,currentColor 25%,transparent);border-radius:var(--cx-radius,4px)}
[data-gd-store-collection] [data-gd-store-collection-off] small{display:block;margin-top:3px;opacity:.85}
[data-gd-store-ways]{margin:16px 0 8px}
[data-gd-store-ways] button{width:100%;height:100%;min-height:44px}
@media(max-width:1000px){[data-gd-store-layout]{grid-template-columns:200px minmax(0,1fr)}[data-gd-store-sidebar]{padding:8px 12px 0}[data-gd-store-nav] [data-cx-rubric]{padding:9px 8px!important}}
@media(max-width:700px){[data-gd-store-layout]{grid-template-columns:72px minmax(0,1fr)}[data-gd-store-sidebar]{padding:8px 8px 0 12px}[data-gd-store-nav] [data-cx-head],[data-gd-store-nav] [data-cx-rubric] span{display:none}[data-gd-store-nav] [data-cx-rubric]{justify-content:center!important;padding:10px 6px!important}[data-gd-store-nav] [data-cx-rubric] svg{font-size:19px;display:inline}}

[data-gd-store-secondary] button{min-width:0;min-height:36px;padding:8px 12px;font-size:${FS_META}}
[data-gd-store-tools]{margin-top:12px;padding:16px;border:1px solid color-mix(in srgb,currentColor 12%,transparent);border-radius:9px;font-size:${FS_META}}
[data-gd-store-tools] button{margin:4px 8px 4px 0}
[data-gd-settings-categories]{max-width:1100px}
[data-gd-settings-categories] button{height:100%;min-height:85px;border-radius:10px}
@media(prefers-reduced-motion:reduce){[data-gd-tile-cover]{transition:none}}
:where([data-gd-store-shell]) .DialogButton.gpfocus:not(.gd-primary-install),:where([data-gd-store-shell]) .DialogButton:focus-visible:not(.gd-primary-install){background:${gx.accent}!important;color:${gx.onAccent}!important;outline:none}
:where([data-gd-store-shell]) .DialogButton.gpfocus svg,:where([data-gd-store-shell]) .DialogButton:focus-visible svg{color:inherit;fill:currentColor}
[data-gd-store-ways] .cx-button,[data-gd-store-collection] .cx-button{width:100%;height:100%;padding-left:14px;padding-right:14px}
[data-gd-store-collection] .cx-button>span:last-child{display:flex;flex-direction:column;align-items:center;gap:4px}
[data-gd-store-tools] .cx-button{margin:4px 8px 4px 0}
[data-gd-store-parts] .cx-button,[data-gd-store-parts] [data-gd-store-collection-off]{width:100%;height:100%;min-height:calc(var(--gd-part-button,60px) * var(--cx-text-scale,1))!important;box-sizing:border-box;padding:6px 16px!important;border-radius:999px;font-size:var(--gd-fs-body, calc(18px * var(--cx-text-scale, 1)))!important;line-height:1.2;white-space:normal}
[data-gd-store-parts] .cx-button>span:last-child,[data-gd-store-parts] [data-gd-store-collection-off]{display:flex;flex-direction:row;flex-wrap:wrap;align-items:baseline;align-content:center;justify-content:center;gap:0 10px;text-align:center}
[data-gd-store-parts] .cx-button small,[data-gd-store-parts] [data-gd-store-collection-off] small{margin:0;font-size:${FS_META};font-weight:400;opacity:.7;font-variant-numeric:tabular-nums}
[data-gd-store-parts] .cx-button.gpfocus small,[data-gd-store-parts] .cx-button:focus-visible small{color:inherit!important;opacity:1}
[data-gd-store-page] .cx-button.gpfocus,[data-gd-store-page] .cx-button:focus-visible{box-shadow:${gx.ringArt}!important}
[data-gd-store-parts] [data-gd-store-ways]{margin:16px 0 0}
[data-gd-store-parts]>section:first-child [data-gd-grid-row]:first-child .cx-button{scroll-margin:var(--gd-part-top,0px) 0 var(--gd-part-under,0px)}
[data-gd-store-nav] [data-cx-rubric]{font-size:min(var(--gd-fs-body, calc(18px * var(--cx-text-scale, 1))),20.5px)!important;padding-right:8px!important}
`;

/** Steam's section titles in the Catalogue (« 34 365 jeux · Page 1/955 ») in sentence case, at the title's size. * the class is DFL's, else Steam's alias on the new client (core/steamClassNames), read when the shell is drawn, not at load. */
export function sectionTitleCss(doc?: any): string {
  const title = steamClassOf(quickAccessControlsClasses, 'PanelSectionTitle', GD_STEAM_CLASSES.sectionTitle, doc);
  return title ? `[data-gd-store-shell] .${title}{text-transform:none!important;letter-spacing:0!important;font-size:var(--gd-fs-title,22px)!important;font-weight:700!important;line-height:1.25!important}` : '';
}

/** The rail of the Catalogue: the console's own (CxRail), as in every page of the console. The line that keeps the focus
 * opens its rubric (`onFocusLine`, the shell waits CX_RAIL_FOCUS_OPEN_MS); ▶ or A on the open line goes into its content
 * (`onEnter`); ▶ on a line not open yet opens it and the focus stays on the line — never in the page of another rubric. */
export function StoreTabs({ view, setView, selectedTab, onFocusLine, onEnter }: { view: string; setView: (v: string) => void; selectedTab: number;
  onFocusLine?: (id: string, line: string) => void; onEnter?: () => void }) {
  const active = STORE_TABS[storeTabIndex(view, selectedTab)].view;
  const icons = [FaCompass, FaStore, FaDownload, FaGamepad];
  const rubrics = STORE_TABS.map((tab, idx) => ({ id: tab.view, label: tab.label, icon: icons[idx] }));
  // The rail's head is the place (« Catalogue ») and the console's motif under it — no monogram, no « Store », no slogan.
  return <div ref={watchRailWords} data-gd-store-nav style={{ width: '100%', padding: '3px 0 14px' }}><StoreTheme /><style>{STORE_CSS + sectionTitleCss()}</style>
    <CxRail title={tr('Catalogue', 'Catalog')} rubrics={rubrics} open={active} onPick={setView} onFocusLine={onFocusLine} onEnter={onEnter} />
  </div>;
}
