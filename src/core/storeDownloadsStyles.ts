import { gx } from './gdLook';
/** Downloads inside GameDeck Store only; Steam/QAM and other plugins keep their styles. */
// .gd-store-download-card: One supple line: the picture, the words, then the buttons, each as wide as what it says. When the
//   words would have less than 320 px, the buttons go under them together, at the right: never a label cut nor broken, in any
//   language nor size of text.
export const STORE_DOWNLOADS_CSS = `[data-gd-store-downloads]{font-variant-numeric:tabular-nums}
[data-gd-store-downloads]{display:flex;flex-direction:column;gap:12px;min-width:0;padding-bottom:28px}
[data-gd-store-downloads] *{box-sizing:border-box}
.gd-store-download-list{display:flex!important;flex-direction:column!important;gap:12px!important;min-width:0}
.gd-store-download-card{display:flex!important;flex-wrap:wrap;align-items:center;gap:12px 20px;padding:16px;border-radius:12px;background:${gx.raised};scroll-margin:40px;min-width:0}
.gd-store-download-art{flex:0 0 152px;aspect-ratio:16/9;border-radius:8px;overflow:hidden;background:color-mix(in srgb,currentColor 7%,transparent);display:flex;align-items:center;justify-content:center}
.gd-store-download-art img{width:100%;height:100%;display:block;object-fit:cover}
.gd-store-download-art>svg{font-size:32px;opacity:.6}
.gd-store-download-content{flex:1 1 320px;min-width:0;display:flex;flex-direction:column;gap:6px}
.gd-store-download-content h3{margin:0;font-size:var(--gd-fs-body,18px);font-weight:500;line-height:1.3;overflow-wrap:break-word}
.gd-store-download-summary,.gd-store-download-message,.gd-store-download-error{font-size:var(--gd-fs-meta,16px);line-height:1.45;color:${gx.dim};overflow-wrap:break-word}
.gd-store-download-summary b{font-weight:500;color:${gx.text};margin-right:12px}
.gd-store-download-summary b[data-state=active],.gd-store-download-summary b[data-state=ready]{color:${gx.accent}}
.gd-store-download-summary b[data-state=error]{color:${gx.warn}}
.gd-store-download-bar{height:6px;margin-top:6px;border-radius:3px;overflow:hidden;background:color-mix(in srgb,currentColor 16%,transparent)}
.gd-store-download-bar>i{display:block;height:100%;border-radius:3px;background:${gx.accent}}
.gd-store-download-bar[data-state=paused]>i{opacity:.6}
.gd-store-download-error{color:${gx.text}}
.gd-store-download-actions{flex:0 0 auto;margin-left:auto;display:flex!important;gap:12px}
.gd-store-download-action{flex:0 0 auto;width:max-content;white-space:nowrap}
.gd-store-download-empty{display:flex;align-items:center;flex-wrap:wrap;gap:12px 22px}
.gd-store-download-empty p{margin:0;line-height:1.6;opacity:.8}
.gd-store-download-moment{display:flex!important;flex-wrap:wrap;align-items:center;gap:12px 20px;padding:16px;border-radius:12px;border:1px solid ${gx.accent};background:var(--gamedeck-surface,color-mix(in srgb,var(--gd-panel) 65%,var(--gd-base)))}
.gd-store-download-moment h3{flex:1 1 320px;margin:0;font-size:var(--gd-fs-title,20px);font-weight:500;line-height:1.35}
.gd-store-download-moment button{min-height:42px!important;padding:9px 18px!important;display:flex!important;align-items:center;gap:8px}
@media(max-width:1000px){.gd-store-download-art{flex-basis:112px}}
`;
