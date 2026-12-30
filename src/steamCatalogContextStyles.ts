// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
/** Readable Steam-style supplementary cards; native layout and theme remain untouched. */
export const NATIVE_CONTEXT_CSS = `
.gd-native-tab-supplement-content{padding:24px 28px;margin:12px 0 24px;gap:20px;background:var(--gamedeck-background,transparent);color:var(--gamedeck-color,inherit)}
.gd-native-tab-supplement-content [data-gd-native-activity]{grid-template-columns:minmax(240px,1fr) minmax(0,1.7fr);gap:24px;align-items:start}
.gd-native-tab-supplement-content .gd-steam-context-block{padding:20px;border-radius:14px;background:var(--gamedeck-surface,color-mix(in srgb,currentColor 5%,transparent));border:1px solid color-mix(in srgb,currentColor 9%,transparent)}
.gd-native-tab-supplement-content .gd-steam-context-title{font-size:18px;letter-spacing:.02em;font-weight:650;margin-bottom:16px;gap:10px}
.gd-native-tab-supplement-content .gd-steam-stat-row{font-size:${FS_META};padding:10px 0;align-items:start;line-height:1.4}
.gd-native-tab-supplement-content .gd-steam-stat-row>b{text-align:right;overflow-wrap:break-word;max-width:58%;font-weight:600}
.gd-native-tab-supplement-content .gd-steam-stat-row>span{opacity:.68}
.gd-native-tab-supplement-content .gd-steam-news-list{gap:0}
.gd-native-tab-supplement-content .gd-steam-news{padding:18px 0!important;border-bottom:1px solid color-mix(in srgb,currentColor 9%,transparent)}
.gd-native-tab-supplement-content .gd-steam-news b{font-size:16px;font-weight:600;white-space:normal;line-height:1.4}
.gd-native-tab-supplement-content .gd-steam-news span{font-size:${FS_META};margin-top:7px}
.gd-native-tab-supplement-content .gd-steam-news p{font-size:${FS_META};line-height:1.6;-webkit-line-clamp:3;margin-top:10px}
.gd-native-tab-supplement-content .gd-native-feature-media{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;margin-bottom:8px}
.gd-native-tab-supplement-content .gd-native-feature-media img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:5px;background:color-mix(in srgb,currentColor 5%,transparent)}
.gd-native-tab-supplement-content .gd-native-about{margin-top:24px}
.gd-native-tab-supplement-content .gd-native-about h3{font-size:16px;font-weight:600}
.gd-native-tab-supplement-content .gd-native-about p,.gd-native-tab-supplement-content .gd-native-description{font-size:${FS_META};line-height:1.65;opacity:.8;white-space:pre-wrap}
@media(max-width:900px){.gd-native-tab-supplement-content{padding:16px}.gd-native-tab-supplement-content [data-gd-native-activity]{grid-template-columns:1fr}}
`;
