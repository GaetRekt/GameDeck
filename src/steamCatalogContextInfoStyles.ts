import { gx } from './core/gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
export const NATIVE_INFO_CSS = `
[data-gd-native-information],[data-gd-native-community]{display:flex;flex-direction:column;gap:22px;min-width:0}
.gd-game-info-banner{position:relative;isolation:isolate;overflow:hidden;min-height:220px;display:flex;align-items:end;justify-content:space-between;gap:24px;border-radius:10px;padding:24px 28px;box-sizing:border-box;color:${gx.text};background:color-mix(in srgb,${gx.text} 12%,${gx.ink})}
.gd-game-info-banner>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.38;z-index:-2}
.gd-game-info-banner:before{content:'';position:absolute;inset:0;z-index:-1;background:linear-gradient(0deg,color-mix(in srgb,color-mix(in srgb,${gx.text} 5%,${gx.ink}) 93%,transparent),transparent)}
.gd-game-info-banner h2{font-size:30px;line-height:1.15;margin:12px 0;font-weight:700}
.gd-game-info-banner small{font-size:${FS_META};letter-spacing:.14em;opacity:.7}
.gd-game-info-banner p{font-size:${FS_META};opacity:.8;margin:0}
.gd-game-info-score{display:flex;flex-direction:column;align-items:center;flex:0 0 auto;gap:4px;background:color-mix(in srgb,${gx.shade} 33%,transparent);border:1px solid color-mix(in srgb,${gx.text} 16%,transparent);padding:12px 18px;border-radius:9px}
.gd-game-info-score b{font-size:34px}.gd-game-info-score span{font-size:${FS_META};opacity:.7}
.gd-game-info-columns{display:grid!important;grid-template-columns:minmax(0,1.5fr) minmax(260px,1fr);align-items:start;gap:24px}
.gd-game-info-main,.gd-game-info-side,.gd-game-info-columns>div{min-width:0;display:flex;flex-direction:column;gap:20px}
.gd-game-info-description{font-size:16px;line-height:1.8;white-space:pre-wrap;overflow-wrap:break-word;margin:0}
.gd-game-info-facts{display:flex;flex-direction:column;gap:16px;margin:0}
.gd-game-info-facts>div{display:grid;grid-template-columns:minmax(100px,.8fr) minmax(0,1.5fr);gap:16px}
.gd-game-info-facts dt{font-size:${FS_META};opacity:.6}.gd-game-info-facts dd{font-size:16px;line-height:1.5;overflow-wrap:break-word;margin:0}
.gd-game-info-provenance{font-size:${FS_META};line-height:1.5;opacity:.58;margin:0}
.gd-game-info-tags{display:flex;flex-wrap:wrap;gap:8px}.gd-game-info-tags>span{padding:7px 10px;border-radius:6px;background:color-mix(in srgb,currentColor 8%,transparent);font-size:var(--gd-fs-meta,16px)}
.gd-native-reader[data-gd-native-scroll]{box-sizing:border-box;max-height:min(460px,55vh);overflow:auto;scrollbar-width:none;scroll-margin:110px 0 30px}
.gd-native-reader.gpfocus,.gd-native-tab-supplement-content [data-gd-native-stop].gpfocus{box-shadow:${gx.ring};outline:none}
.gd-native-tab-supplement-content .gd-native-news-action{display:flex!important;flex-direction:column;align-items:start!important;text-align:left!important;width:100%!important;white-space:normal!important;height:auto!important;min-height:0!important;border-radius:6px;background:transparent!important;color:inherit!important;scroll-margin:110px 0 30px}
.gd-native-news-action>small{font-size:${FS_META};opacity:.6;margin-top:12px}
.gd-native-screenshot-action{display:block!important;width:100%!important;padding:0!important;overflow:hidden}.gd-native-screenshot-action img{display:block;width:100%;aspect-ratio:16/9;object-fit:cover}
@media(max-width:900px){.gd-game-info-columns{grid-template-columns:1fr}.gd-game-info-banner{min-height:180px}.gd-game-info-banner h2{font-size:24px}}
`;
