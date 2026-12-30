import { gx } from './gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
export const GAME_VERSION_CSS = `
[data-gd-version-details]{--gd-version-accent:${gx.accent};display:flex;flex-direction:column;gap:16px;min-width:0;color:inherit;line-height:1.5}
[data-gd-version-details] *{box-sizing:border-box}
.gd-version-status{display:flex;align-items:center;gap:9px;font-size:${FS_META};font-weight:600;flex-wrap:wrap}
.gd-version-status svg{font-size:17px;flex-shrink:0;color:${gx.accent}}
.gd-version-status[data-update=true]{color:${gx.accent}}
.gd-version-comparison{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,160px),1fr));gap:12px;min-width:0}
.gd-version-fact{min-width:0;padding:14px;border-radius:10px;background:color-mix(in srgb,currentColor 4%,transparent);border:1px solid color-mix(in srgb,currentColor 12%,transparent)}
.gd-version-fact[data-current]{background:${gx.surfaceFocus};border-color:color-mix(in srgb,${gx.place} 55%,transparent)}
.gd-version-fact>small{display:flex;align-items:center;gap:7px;font-size:${FS_META};line-height:1.4;opacity:.75;margin-bottom:8px}
.gd-version-fact>strong{font-size:clamp(18px,2vw,25px);line-height:1.25;letter-spacing:.01em;font-variant-numeric:tabular-nums;overflow-wrap:break-word;display:block}
.gd-version-source{display:flex;flex-wrap:wrap;gap:7px 14px;font-size:${FS_META};opacity:.8;min-width:0}
.gd-version-source>span{display:inline-flex;align-items:baseline;gap:6px;overflow-wrap:break-word;min-width:0}
.gd-version-source svg{align-self:center;flex-shrink:0}
.gd-version-availability{border-top:1px solid color-mix(in srgb,currentColor 12%,transparent);padding-top:12px;font-size:${FS_META};display:flex;align-items:baseline;gap:8px;overflow-wrap:break-word}
.gd-version-note{font-size:${FS_META}!important;line-height:1.6;opacity:.72;margin:0!important}
`;
