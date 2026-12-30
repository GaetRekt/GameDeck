import { gx } from './gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
export const MANAGED_LIBRARY_CARDS_CSS=`
[data-gd-managed-card] [data-pp-lib-badge],[data-gd-managed-card] [data-pp-game-badge]{display:none!important}
[data-gd-managed-games]{min-width:0;padding-bottom:72px}
[data-gd-managed-card]{box-sizing:border-box;position:relative;min-width:0;border:1px solid color-mix(in srgb,currentColor 10%,transparent);border-radius:10px;overflow:hidden;background:var(--gamedeck-surface,color-mix(in srgb,currentColor 4%,transparent));color:inherit;cursor:pointer;text-align:left;scroll-margin-block:12px 64px;outline:2px solid transparent;outline-offset:1px;transition:background .12s,border-color .12s}
[data-gd-managed-card].gpfocus,[data-gd-managed-card].gpfocuswithin,[data-gd-managed-card]:focus-visible{box-shadow:${gx.ring};outline-color:transparent;border-color:currentColor;background:color-mix(in srgb,currentColor 10%,var(--gd-panel,color-mix(in srgb,${gx.text} 15%,${gx.ink})))}
[data-gd-managed-card][data-layout=list]{display:flex;align-items:center;gap:14px;padding:12px;min-height:94px}
[data-gd-managed-card][data-layout=grid]{display:flex;flex-direction:column;height:100%}
[data-gd-managed-copy]{min-width:0;flex:1;display:flex;flex-direction:column;gap:8px}
[data-layout=grid]>[data-gd-managed-copy]{padding:12px}
[data-gd-managed-title]{font-size:16px;font-weight:650;line-height:1.35;overflow-wrap:break-word}
[data-layout=grid] [data-gd-managed-title]{font-size:16px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:38px}
[data-gd-managed-badges]{display:flex;align-items:center;flex-wrap:wrap;gap:4px 8px;font-size:${FS_META};line-height:1.25}
[data-gd-managed-badges]>span{display:inline-flex;align-items:center;gap:5px;padding:3px 7px;border-radius:5px;background:color-mix(in srgb,currentColor 7%,transparent);max-width:100%;overflow-wrap:break-word}
[data-gd-managed-badges] [data-installed]{color:var(--gamedeck-success,var(--gd-success,inherit))}
[data-gd-managed-badges] [data-update]{color:${gx.accent}}
[data-gd-managed-meta]{font-size:${FS_META};line-height:1.3;opacity:.72;overflow-wrap:break-word}
[data-layout=grid] [data-gd-managed-meta]{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
[data-gd-managed-open]{flex-shrink:0;opacity:.5;margin:0 6px}
[data-gd-managed-art]{position:relative;isolation:isolate;overflow:hidden;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:8px;flex:0 0 104px;width:104px;height:64px;border-radius:5px;background:color-mix(in srgb,currentColor 5%,var(--gd-panel,color-mix(in srgb,${gx.text} 15%,${gx.ink})))}
[data-gd-managed-art]>svg{font-size:28px;opacity:.3}
[data-gd-fallback-card]{position:absolute;inset:0;display:flex;flex-direction:column;justify-content:space-between;align-items:flex-start;gap:6px;padding:8px 10px;box-sizing:border-box;text-align:left;background:linear-gradient(165deg,color-mix(in srgb,${gx.accent} 16%,${gx.ink}) 0%,color-mix(in srgb,${gx.accent} 6%,${gx.ink}) 55%,${gx.ink} 100%)}
[data-gd-fallback-system]{color:${gx.accent};font-weight:700;font-size:${FS_META};line-height:1.2;text-transform:none;letter-spacing:0}
[data-gd-fallback-title]{color:${gx.text};font-weight:700;font-size:calc(18px * var(--cx-text-scale, 1));line-height:1.25;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:4;overflow:hidden;overflow-wrap:break-word;text-transform:none;letter-spacing:0}
[data-gd-managed-art]>small{font-size:${FS_META};opacity:.5;text-align:center}
[data-gd-managed-art]>img{position:absolute;inset:0;width:100%;height:100%}
[data-gd-managed-art][data-portrait]{flex:none;width:100%;height:clamp(150px,26vh,260px);border-radius:0;border-bottom:1px solid color-mix(in srgb,currentColor 8%,transparent)}
[data-gd-managed-empty]{text-align:center;padding:28px 16px;opacity:.75;line-height:1.6}
@media(max-width:800px){[data-gd-managed-card][data-layout=list]{gap:10px;padding:10px}[data-gd-managed-art]:not([data-portrait]){width:76px;flex-basis:76px;height:54px}[data-gd-managed-title]{font-size:16px}}
@media(max-height:520px){[data-gd-managed-card][data-layout=grid] [data-gd-managed-copy]{gap:5px;padding:9px 10px}[data-gd-managed-card][data-layout=grid] [data-gd-managed-meta]{-webkit-line-clamp:1}[data-gd-managed-card][data-layout=grid] [data-gd-managed-badges]{gap:2px 6px;line-height:1.15}[data-gd-managed-card][data-layout=grid] [data-gd-managed-badges]>span{padding:1px 6px}}
@media(prefers-reduced-motion:reduce){[data-gd-managed-card]{transition:none}}
`;
