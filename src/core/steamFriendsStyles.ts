import { gx } from './gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
/** Owned surfaces only; preserve Steam fonts, controller focus and theme palette. */
export const STEAM_FRIENDS_CSS = `
[data-gd-friends-panel]{box-sizing:border-box;min-width:0;width:100%;padding:18px;border-radius:14px;color:inherit;background:var(--gamedeck-surface,color-mix(in srgb,currentColor 5%,transparent));border:1px solid color-mix(in srgb,currentColor 12%,transparent);scroll-margin:32px}
[data-gd-friends-panel].gpfocus,[data-gd-friends-panel].gpfocuswithin{box-shadow:${gx.ring};outline:none}
[data-gd-friends-panel]>header{display:flex;gap:12px;align-items:center}
[data-gd-friends-panel] h3{font-size:18px;font-weight:650;margin:0 0 5px}
[data-gd-friends-panel] p{font-size:${FS_META};line-height:1.45;opacity:.7;margin:4px 0}
[data-gd-friend-counts]{display:flex;gap:16px;flex-wrap:wrap;margin:14px 0;font-size:${FS_META}}
[data-gd-friend-counts] b{font-size:20px;font-variant-numeric:tabular-nums}
[data-gd-friends-panel] ul{list-style:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin:16px 0 4px;padding:0}
[data-gd-friends-panel] li{display:flex;align-items:center;gap:9px;min-width:0;padding:7px 0}
[data-gd-friends-panel] li img,[data-gd-friend-placeholder]{width:42px;height:42px;flex:0 0 42px;object-fit:cover;border-radius:50%;background:color-mix(in srgb,currentColor 10%,transparent)}
[data-gd-friend-placeholder]{display:grid;place-items:center}
[data-gd-friends-panel] li>div{min-width:0}
[data-gd-friends-panel] li b{display:block;font-size:${FS_META};overflow-wrap:break-word}
[data-gd-friends-panel] li small{font-size:${FS_META};opacity:.7}
[data-gd-friends-panel] [data-gd-friend-state=playing] img{box-shadow:0 0 0 2px ${gx.accent}}
[data-gd-friends-panel] [data-gd-friend-state=playing] small{color:${gx.accent};opacity:1}
[data-gd-friends-panel]>footer{font-size:${FS_META};opacity:.55;margin-top:14px}
`;
