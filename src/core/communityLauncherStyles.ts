import { gx } from './gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
// .cx-button[data-gd-launcher-card]: The kit's button as a card (the client's name, what it supports, its state, in a column on
//   the left) or a line of words (a server, a base game); colours and focus stay the kit's
export const COMMUNITY_LAUNCHER_CSS=`
[data-gd-launchers]{min-width:0;padding-bottom:16px}
[data-gd-launchers] h1{font-size:clamp(23px,3vw,36px);margin:6px 0 12px}
[data-gd-launchers] p{line-height:1.55;overflow-wrap:break-word;font-size:${FS_META}}
[data-gd-launcher-card]:not([data-gd-store-tile]){display:flex!important;flex-direction:column;align-items:start!important;justify-content:start!important;gap:9px;min-width:0!important;width:100%;height:100%;min-height:150px;text-align:left;white-space:normal!important;padding:18px!important;border-radius:12px;background:var(--gamedeck-surface,var(--gd-panel));color:inherit}
[data-gd-launcher-card]:not([data-gd-store-tile])>b{font-size:18px}[data-gd-launcher-card]:not([data-gd-store-tile])>span{font-size:${FS_META};line-height:1.5;overflow-wrap:break-word}
[data-gd-launcher-bases]{min-width:0;margin-top:20px}
[data-gd-launcher-base]{display:flex;flex-direction:column;gap:12px;padding:14px;border:1px solid color-mix(in srgb,currentColor 16%,transparent);border-radius:12px;min-width:0;height:100%;box-sizing:border-box}
[data-gd-launcher-base]>button{width:100%!important;min-width:0!important;white-space:normal!important;height:auto!important;min-height:48px;padding:12px!important;text-align:left}
[data-gd-launcher-refresh]{width:fit-content!important;max-width:100%;min-width:0!important;min-height:44px;height:auto!important;padding:10px 18px!important;white-space:normal!important;text-align:left}
[data-gd-launcher-back]{width:fit-content!important;min-width:0!important;max-width:100%;min-height:44px;height:auto!important;padding:10px 18px!important;white-space:normal!important}
[data-gd-launcher-pair]{padding:16px;margin:14px 0;border:1px solid color-mix(in srgb,currentColor 18%,transparent);border-radius:12px;min-width:0}
[data-gd-launcher-actions]{min-width:0;margin-top:14px}
[data-gd-launcher-actions] button{min-width:0!important;width:100%!important;white-space:normal!important;min-height:44px;height:auto!important}
[data-gd-launcher-servers]{min-width:0;margin-top:12px;display:flex;flex-direction:column;gap:8px}
[data-gd-launcher-servers] button{min-width:0!important;width:100%!important;white-space:normal!important;min-height:44px;height:auto!important}
[data-gd-launcher-server]{display:flex!important;flex-direction:column;align-items:start!important;gap:3px;text-align:left;padding:10px 14px!important}
[data-gd-launcher-server]>span{font-size:${FS_META};opacity:.8;overflow-wrap:break-word}
[data-gd-launcher-notice],[data-gd-launcher-busy]{margin:14px 0;padding:12px;border-left:3px solid ${gx.accent};background:var(--gamedeck-surface,var(--gd-panel));border-radius:6px;font-size:${FS_META};line-height:1.5}
[data-gd-launcher-input]{min-width:0;display:flex;flex-direction:column;gap:6px;font-size:${FS_META};line-height:1.45;overflow-wrap:break-word}
[data-gd-launcher-input] dl{display:flex;flex-direction:column;gap:6px;margin:0}[data-gd-launcher-input] dl>div{display:flex;flex-wrap:wrap;gap:4px 10px}[data-gd-launcher-input] dt{font-weight:600}[data-gd-launcher-input] dd{margin:0;min-width:0}
[data-gd-launcher-input] small{font-size:${FS_META};opacity:.75}
.cx-button[data-gd-launcher-card]{min-height:150px;border-radius:12px;padding:18px;justify-content:flex-start;align-items:flex-start;text-align:left}.cx-button[data-gd-launcher-card]>span:last-child{display:flex;flex-direction:column;align-items:flex-start;gap:9px;font-weight:400}.cx-button[data-gd-launcher-card] b{font-size:18px;font-weight:700}
.cx-button[data-gd-launcher-server]>span:last-child{display:flex;flex-direction:column;align-items:flex-start;gap:3px;font-weight:400}.cx-button[data-gd-launcher-server] b,.cx-button[data-gd-launcher-server]>span:last-child>:first-child{font-weight:700}[data-gd-launcher-base]>.cx-button,[data-gd-launcher-actions] .cx-button,[data-gd-launcher-servers] .cx-button{width:100%;min-width:0}[data-gd-launcher-base]>.cx-button,[data-gd-launcher-server].cx-button{border-radius:12px;justify-content:flex-start;text-align:left}
`;
