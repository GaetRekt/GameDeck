import { gx } from './core/gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
/** Native-sized flat rows; all rules remain scoped to GameDeck. */
// .gd-dl-host: GameDeck's lines inside Steam's Downloads page (steamDownloadsInline.tsx). Steam's classes, read from its own
//   lines, carry sizes, focus and theme; these rules only add what Steam's lines do not have, and copy the measured layout of
//   Steam's line for a page without any Steam line to read from (.gd-dl-own).
// .gd-dl-own .gd-steam-row-state,.gd-dl-own .gd-dl-date: The charter's floor, sentence case, the row's colour a little paler
// .gd-dl-row .gd-steam-row-state,.gd-dl-row .gd-dl-date,.gd-dl-row…: GameDeck's lines and its heading wear Steam's classes,
//   read from Steam's own lines; without a theme those write 13 px spaced capitals. Inside GameDeck's own lines and heading only:
//   the charter's 16 px, sentence case. Steam's own sections and their counters (« À suivre (0) ») are not touched.
// .gd-dl-hero: Steam's large header, measured on its own active download.
// .gd-dl-idle: Steam's empty header zone at rest says the free space — read only, never under the focus
// .gd-dl-row .gd-steam-row-details,.gd-dl-row .gd-dl-date,.gd-dl-row…: Figures that change in place keep their width (speeds,
//   sizes, percentages, times)
export const DOWNLOADS_CSS=`
#gamedeck-steam-downloads-slot.gd-downloads-embedded-host{padding-inline:var(--gd-downloads-native-inset,24px)}
.gamedeck-steam-downloads{width:100%;max-width:none;box-sizing:border-box;margin:2px 0 12px;color:var(--gamedeck-color,inherit);background:transparent}
.gamedeck-steam-downloads .gd-native-heading{min-height:30px;display:flex;align-items:center;justify-content:space-between;gap:16px;padding:4px 0;margin-bottom:4px}
.gamedeck-steam-downloads .gd-native-heading-title{display:flex;align-items:baseline;gap:8px;font-weight:600;font-size:16px}
.gamedeck-steam-downloads .gd-native-heading-title small{font-size:${FS_META};opacity:.65}
.gamedeck-steam-downloads .gd-native-heading-speed{display:flex;align-items:center;gap:10px;font-size:${FS_META};white-space:nowrap}
.gamedeck-steam-downloads .gd-native-spark{width:110px;height:20px;color:${gx.accent};opacity:.9}
.gamedeck-steam-downloads .gd-grid-list{width:100%;display:flex!important;flex-direction:column!important;gap:0!important;max-height:min(48vh,420px);overflow-y:auto;overscroll-behavior:contain;scroll-padding:6px;padding:4px 0;box-sizing:border-box}
.gamedeck-steam-downloads .gd-download-section{margin:8px 0 2px;font-size:16px;line-height:20px;font-weight:700;opacity:.7}
.gamedeck-steam-downloads .gd-download-section small{font:inherit;letter-spacing:0;text-transform:none;margin-left:10px;font-weight:400}
.gd-steam-placeholder{width:100%;height:100%;display:flex;align-items:center;justify-content:center;opacity:.5;font-size:22px}
.gamedeck-steam-downloads .gd-download-empty{padding:12px 0;font-size:${FS_META};opacity:.7}

.gd-dl-host{display:block;box-sizing:border-box;padding-inline:var(--gd-dl-inset,12px)}
.gd-dl-host:empty{display:none}
.gd-dl-host-now{margin-top:12px}
.gd-dl-host-hero{position:absolute;inset:0;z-index:3;padding:0}
:has(> .gd-dl-host-next .gd-dl-row)>[role="list"]>div:not([role="listitem"]){display:none!important}
.gd-dl-row .gd-steam-row{display:contents}
.gd-dl-row .gd-dl-text{flex:1 1 auto;min-width:0;display:flex;align-items:center;gap:16px}
.gd-dl-row .gd-steam-row-content{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;justify-content:center}
.gd-dl-row:has([data-gd-transfer-track])>.gd-dl-inner,.gd-dl-row:has(.gd-steam-row-error,.gd-steam-row-note)>.gd-dl-inner{height:auto!important;min-height:75px}
.gd-dl-row .gd-dl-title-line,.gd-dl-row .gd-steam-row-title{min-width:0}
.gd-dl-row .gd-steam-row-title b{font:inherit;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gd-dl-mark{flex:0 0 auto;margin-inline-start:10px;font-size:16px;line-height:20px;font-weight:600;opacity:.6}
.gd-dl-row .gd-steam-progress-slot{height:4px;margin:6px 0 4px;display:flex;align-items:center}.gd-dl-row .gd-steam-progress-slot>*{width:100%}
.gd-dl-row [class*="ProgressBar"]{min-height:4px!important;height:4px!important}
.gd-dl-row .gd-steam-row-details,.gd-dl-row .gd-steam-row-note,.gd-dl-row .gd-steam-row-error{font-size:16px;line-height:20px;opacity:.7;overflow-wrap:break-word}
.gd-dl-row .gd-steam-row-error{color:var(--gamedeck-error,${gx.error});opacity:1}
.gd-dl-row .gd-steam-row-art{position:relative;width:136px;height:64px;border-radius:var(--gd-dl-capsule-radius,25px);overflow:hidden;background:color-mix(in srgb,${gx.text} 6%,transparent)}
.gd-dl-row .gd-dl-buttons,.gd-dl-row .gd-dl-button-box{display:flex;align-items:center;justify-content:flex-end;gap:12px}
.gd-dl-row .gd-dl-button-box{min-width:132px}
.gd-dl-row .gd-steam-action span,.gd-dl-hero .gd-steam-action span{position:absolute!important;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.gd-dl-own{display:block;height:auto;color:color-mix(in srgb,${gx.text} 86%,transparent)}
.gd-dl-own>.gd-dl-inner{display:flex;align-items:center;min-height:75px;padding:4px 12px;border-radius:25px;box-sizing:border-box}
.gd-dl-own.gpfocus>.gd-dl-inner,.gd-dl-own:focus-within>.gd-dl-inner{background:color-mix(in srgb,${gx.text} 15%,transparent);color:${gx.text}}
.gd-dl-own .gd-dl-grid{flex:1 1 auto;min-width:0;display:flex;align-items:center;gap:24px}
.gd-dl-own .gd-steam-row-title{display:flex;align-items:center;font-size:18px;line-height:22px;margin-bottom:1px}
.gd-dl-own .gd-steam-row-state,.gd-dl-own .gd-dl-date{font-size:16px;line-height:20px;font-weight:600;opacity:.72}
.gd-dl-own .gd-dl-date{font-size:16px;line-height:22px}
.gd-dl-row .gd-steam-row-state,.gd-dl-row .gd-dl-date,.gd-dl-row .gd-steam-row-details,.gd-dl-row .gd-steam-row-title,.gd-dl-heading .gd-dl-heading-label,.gd-dl-heading .gd-dl-heading-label *{text-transform:none!important;letter-spacing:0!important}
.gd-dl-row .gd-steam-row-state,.gd-dl-row .gd-dl-date,.gd-dl-heading .gd-dl-heading-label,.gd-dl-heading .gd-dl-heading-label *{font-size:max(16px,1em)!important}
.gd-dl-row .gd-dl-date{flex:0 0 21em;width:21em;min-width:0;text-align:end;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gd-dl-row .gd-dl-button-box:empty{min-width:0}
.gd-dl-own .gd-steam-action,.gd-dl-round{min-width:0!important;width:36px!important;height:36px!important;padding:0!important;border-radius:50%!important;display:flex!important;align-items:center;justify-content:center;position:relative}
.gd-dl-own .gd-steam-action svg,.gd-dl-round svg{width:18px;height:18px}
.gd-dl-hero{position:absolute;inset:0;display:flex;overflow:hidden;border-radius:25px;background:var(--gd-dl-hero-bg,color-mix(in srgb,${gx.text} 4%,${gx.ink}));color:${gx.text};container-type:size}
.gd-dl-hero.gpfocus,.gd-dl-hero:focus-within{background:var(--gd-dl-hero-focus,color-mix(in srgb,${gx.text} 18%,${gx.ink}))}
.gd-dl-hero-art{position:relative;flex:0 0 55%;min-width:0;overflow:hidden}
.gd-dl-hero-backdrop{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.85;-webkit-mask-image:linear-gradient(90deg,${gx.shade} 50%,transparent);mask-image:linear-gradient(90deg,${gx.shade} 50%,transparent)}
.gd-dl-hero-capsule{position:absolute;left:20px;top:14px;width:min(375px,46%);aspect-ratio:460/215;border-radius:12px;overflow:hidden;background:color-mix(in srgb,${gx.text} 6%,transparent);box-shadow:0 8px 24px color-mix(in srgb,${gx.shade} 50%,transparent)}
.gd-dl-hero-graph{position:absolute;left:100px;right:0;bottom:0;width:calc(100% - 100px);height:50%;opacity:.8;color:${gx.accent}}
.gd-dl-hero-info{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;gap:5px;padding:min(60px,20cqh) 12px 12px;box-sizing:border-box}
.gd-dl-hero-stats{display:flex;gap:12px}.gd-dl-hero-stats>div{flex:1 1 0;min-width:0;display:flex;flex-direction:column}
.gd-dl-hero-stats small{font-size:16px;line-height:20px;font-weight:600;opacity:.72}
.gd-dl-hero-stats b{font-size:16px;line-height:20px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gd-dl-hero-title{display:flex;align-items:center;min-width:0;margin-top:6px;font-size:18px;line-height:22px}.gd-dl-hero-title b{font-weight:400;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gd-dl-hero-state{font-size:16px;line-height:20px;font-weight:600;opacity:.72;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gd-dl-hero-bar{margin-top:auto;display:flex;align-items:center;gap:12px}.gd-dl-hero-bar .gd-steam-progress-slot{flex:1 1 auto;display:flex}.gd-dl-hero-bar .gd-steam-progress-slot>*{width:100%}
.gd-dl-heading{margin-top:12px}
.gd-dl-idle{position:absolute;inset:0;display:flex;align-items:flex-end;gap:64px;padding:0 32px 32px;color:color-mix(in srgb,${gx.text} 86%,transparent);pointer-events:none;font-variant-numeric:tabular-nums}
.gd-dl-idle-free{font-size:32px;line-height:1.1;font-weight:300}.gd-dl-idle-free b{font-weight:700}
.gd-dl-idle-label{margin-top:6px;font-size:16px;opacity:.72}
.gd-dl-idle-bar{margin-top:12px;width:min(360px,40vw);height:6px;border-radius:3px;background:color-mix(in srgb,${gx.text} 12%,transparent);overflow:hidden}.gd-dl-idle-bar>span{display:block;height:100%;background:${gx.accent}}
.gd-dl-idle-drive[data-short] .gd-dl-idle-bar>span{background:${gx.warn}}
.gd-dl-row .gd-steam-row-details,.gd-dl-row .gd-dl-date,.gd-dl-row .gd-steam-row-state,.gd-dl-hero-stats,.gd-dl-hero-state,.gd-dl-row .gd-install-percent{font-variant-numeric:tabular-nums}
@container (max-height:180px){.gd-dl-hero .gd-dl-hero-stats{display:none}}
@media(max-width:600px){.gd-dl-row .gd-dl-date{flex:0 0 8em;width:8em}.gd-dl-own .gd-dl-grid{flex-wrap:wrap;gap:12px}.gd-dl-own .gd-steam-row-art{width:72px;height:48px}.gd-dl-own .gd-dl-buttons{flex:1 0 100%}}
`;
