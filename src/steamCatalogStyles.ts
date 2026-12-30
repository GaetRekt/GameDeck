import type React from 'react';
import { NATIVE_CONTEXT_CSS } from './steamCatalogContextStyles';
import { gx } from './core/gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
export const primaryActionStyle: React.CSSProperties = {
  minWidth: 190,
  width: 'auto',
  height: 48,
  padding: '0 22px',
  fontSize: 16,
  fontWeight: 700,
  display: 'inline-flex',
  flex: '0 0 auto',
  alignItems: 'center',
  justifyContent: 'center',
  gap: 9,
};
export const secondaryActionStyle: React.CSSProperties = {
  minWidth: 118,
  width: 'auto',
  height: 46,
  padding: '0 18px',
  fontSize: 16,
  fontWeight: 600,
  display: 'inline-flex',
  flex: '0 0 auto',
  alignItems: 'center',
  justifyContent: 'center',
  gap: 7,
};
export const compactTextActionStyle: React.CSSProperties = {
  ...secondaryActionStyle,
  minWidth: 108,
};
export const transferMetricStyle: React.CSSProperties = {
  display:'grid',
  gridTemplateColumns:'repeat(auto-fit,minmax(120px,auto))',
  gap:'4px 18px',
  maxWidth:'100%',
  fontSize:FS_META,
  opacity:.78,
  lineHeight:1.35,
};
export const GAMEDECK_RESPONSIVE_CSS = `
.gd-managed-details-root{box-sizing:border-box;width:100%;display:flex!important;flex-direction:column;}
.gamedeck-play-shell{box-sizing:border-box;width:100%;max-width:none!important;}
.gd-header-row{display:flex;align-items:center;justify-content:space-between;gap:16px;min-width:0;}
.gd-subline{font-size:${FS_META};opacity:.72;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:min(72vw,900px);}
.gd-state-pill{font-size:${FS_META};opacity:.72;flex:0 0 auto;}
.gd-transfer-title{margin-top:2px;font-size:16px;font-weight:650;}
.gd-action-row{display:flex!important;align-items:center;gap:8px;width:100%;max-width:100%;box-sizing:border-box;}
.gd-transfer-actions{justify-content:flex-start;flex-wrap:nowrap!important;max-width:520px;}
.gd-transfer-actions .gd-secondary-action{flex:1 1 0!important;min-width:150px!important;max-width:240px!important;}
.gd-installed-actions{justify-content:flex-start;}
.gd-adopt-header{display:flex!important;flex-direction:column;align-items:flex-start;gap:8px;width:100%!important;}
.gd-adopt-header .gd-adopt-manage-action,.gd-watch-action-row .gd-watch-action{width:420px!important;max-width:100%!important;min-width:0!important;justify-content:center!important;}
.gd-watch-action-row{justify-content:flex-start!important;}
.gamedeck-native-install-action{position:relative;}
.gd-source-picker{width:min(560px,100%);margin-top:2px;}
.gd-small-label{font-size:${FS_META};opacity:.7;margin-bottom:5px;}
.gd-message{font-size:${FS_META};margin-top:2px;max-width:100%;overflow-wrap:break-word;}
.gd-native-primary-status{font-size:${FS_META};opacity:.68;margin-top:2px;}
.gd-native-transfer-status{display:block;margin:0 0 2px;}
.gd-managed-native-compact{margin:0!important;padding:0!important;--gd-play-inset:clamp(12px,2vw,26px);position:relative;z-index:2;}.gd-managed-native-compact.gd-managed-native-transfer-live{margin-top:-70px!important;}
.gd-native-managed-strip{box-sizing:border-box;width:fit-content;max-width:min(760px,calc(100% - (var(--gd-play-inset) * 2)));display:flex;align-items:center;gap:8px;min-height:26px;margin:5px 0 6px var(--gd-play-inset);padding:4px 8px;border-radius:6px;background:color-mix(in srgb,${gx.ink} 50%,transparent);border:1px solid color-mix(in srgb,${gx.text} 5.5%,transparent);font-size:${FS_META};line-height:1.2;opacity:.84;pointer-events:none;}
.gd-native-managed-strip>span{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.gd-native-managed-strip .gd-native-primary-status{margin:0;margin-left:auto;flex:0 1 auto;}
.gd-native-managed-update{margin-left:auto;color:${gx.accent};font-weight:650;}
.gd-native-managed-message{margin:2px 8px 4px;}
.gd-native-play-companion-host{display:inline-flex!important;align-items:stretch!important;margin-left:8px!important;min-width:0!important;width:max-content!important;max-width:236px!important;position:relative!important;vertical-align:top!important;flex:0 0 auto!important;overflow:visible!important;}.gd-native-game-heading{display:flex;align-items:baseline;gap:12px;position:absolute;left:var(--gd-native-title-offset,0px);top:-46px;max-width:min(76vw,1000px,var(--gd-native-title-room,76vw));width:max-content;margin:0;line-height:1.2;font-size:28px;font-weight:750;color:var(--gamedeck-color,${gx.text});text-shadow:0 2px 12px ${gx.shade},0 1px 3px color-mix(in srgb,${gx.shade} 80%,transparent);pointer-events:none;overflow-wrap:break-word}.gd-native-play-companion-host[data-gd-companion-placement=fallback] .gd-native-game-heading{position:static;font-size:22px;margin-bottom:10px}
.gd-native-play-companion-stack{position:relative!important;display:inline-flex!important;align-items:stretch!important;height:48px!important;min-width:0!important;}
.gd-native-play-companion-row{display:inline-flex!important;align-items:stretch!important;min-width:0!important;width:auto!important;max-width:100%!important;height:48px!important;}
.gd-native-play-companion-host .gd-native-options-action{height:44px!important;min-width:46px!important;max-width:46px!important;width:46px!important;padding:0!important;font-size:16px!important;white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important;}.gd-native-play-companion-host .gd-native-options-icon-action{border-radius:999px!important;}
.gd-native-play-companion-host .gd-native-play-companion-action{height:44px!important;min-width:160px!important;max-width:224px!important;padding:0 12px 3px!important;font-size:${FS_META}!important;white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important;}
.gd-native-installed-version{align-self:center;padding:3px 7px;border-radius:999px;background:color-mix(in srgb,${gx.text} 7.5%,transparent);font-size:${FS_META};font-weight:700;white-space:nowrap;pointer-events:none;line-height:1.1;opacity:.88;}
.gd-native-companion-percent{font-size:max(16px,.78em);opacity:.72;margin-left:7px;font-variant-numeric:tabular-nums;}
.gd-native-companion-progress{position:absolute;z-index:2;left:8px;right:8px;bottom:3px;height:3px;border-radius:3px;overflow:hidden;background:color-mix(in srgb,${gx.text} 16%,transparent);pointer-events:none;}
.gd-native-companion-progress>span{display:block;height:100%;border-radius:inherit;background:currentColor;opacity:.72;transition:width .2s linear;}
.gd-native-transfer-card{box-sizing:border-box;width:calc(100% - (var(--gd-play-inset) * 2));max-width:none!important;margin:2px 0 4px var(--gd-play-inset);padding:8px 12px 9px;border-radius:10px;background:linear-gradient(135deg,color-mix(in srgb,${gx.text} 10%,color-mix(in srgb,${gx.ink} 92%,transparent)),color-mix(in srgb,${gx.ink} 86%,transparent));border:1px solid color-mix(in srgb,${gx.text} 8%,transparent);border-left:3px solid color-mix(in srgb,${gx.accent} 78%,transparent);box-shadow:inset 0 1px 0 color-mix(in srgb,${gx.text} 3.5%,transparent),0 4px 12px color-mix(in srgb,${gx.shade} 12%,transparent);display:flex;flex-direction:column;gap:5px;overflow:hidden;}
.gd-native-transfer-card.gd-native-transfer-error{border-left-color:color-mix(in srgb,${gx.error} 82%,transparent);background:linear-gradient(135deg,color-mix(in srgb,${gx.error} 22%,color-mix(in srgb,${gx.ink} 74%,transparent)),color-mix(in srgb,${gx.ink} 72%,transparent));}
.gd-native-transfer-head{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:22px;}
.gd-native-transfer-heading{min-width:0;display:flex;flex-direction:row;align-items:baseline;gap:7px;overflow:hidden;}
.gd-native-transfer-heading>b{font-size:${FS_META};font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.gd-native-transfer-kicker{font-size:${FS_META};letter-spacing:.07em;font-weight:700;opacity:.58;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-transform:uppercase;}
.gd-native-transfer-percent{font-size:17px;line-height:1;font-weight:750;font-variant-numeric:tabular-nums;letter-spacing:-.01em;opacity:.92;flex:0 0 auto;}
.gd-native-transfer-percent>small{font-size:${FS_META};margin-left:2px;opacity:.62;}
.gd-native-transfer-bar{margin:0 -1px 1px;min-height:8px;border-radius:999px;overflow:hidden;background:color-mix(in srgb,${gx.text} 8%,transparent);}
.gd-native-transfer-bar>div{min-height:8px!important;height:8px!important;border-radius:999px!important;overflow:hidden!important;}
.gd-native-transfer-metrics{display:flex;align-items:center;gap:5px;flex-wrap:wrap;font-size:${FS_META};line-height:1.15;margin-top:1px;}
.gd-native-transfer-chip{display:inline-flex;align-items:center;gap:4px;min-height:19px;padding:2px 7px;border-radius:999px;background:color-mix(in srgb,${gx.text} 5.5%,transparent);border:1px solid color-mix(in srgb,${gx.text} 4.5%,transparent);opacity:.82;white-space:nowrap;}
.gd-native-transfer-speed{font-weight:700;opacity:.9;}
.gd-native-transfer-volume{opacity:.62;}
.gd-native-transfer-error-text{display:flex;align-items:flex-start;gap:7px;padding:7px 9px;border-radius:6px;background:color-mix(in srgb,${gx.error} 9%,transparent);font-size:${FS_META};line-height:1.3;opacity:.92;}
.gd-native-transfer-error-text>svg{flex:0 0 auto;margin-top:1px;}
.gd-native-transfer-diagnostic{font-size:${FS_META};line-height:1.3;color:color-mix(in srgb,${gx.text} 72%,transparent);padding:0 9px 2px;overflow-wrap:break-word;}
.gd-native-transfer-note{font-size:${FS_META};line-height:1.2;opacity:.62;padding:0 2px;}
.gd-native-transfer-warning{color:${gx.warn};opacity:.9;}
.gd-native-transfer-feedback{font-size:${FS_META};line-height:1.25;padding:5px 8px;border-radius:6px;background:color-mix(in srgb,${gx.accent} 8%,transparent);border:1px solid color-mix(in srgb,${gx.accent} 12%,transparent);opacity:.92;}.gd-native-transfer-feedback-error{color:${gx.error};background:color-mix(in srgb,${gx.error} 9%,transparent);border-color:color-mix(in srgb,${gx.error} 18%,transparent);font-weight:600;}
.gd-native-transfer-actions{display:flex!important;align-items:center;gap:8px;flex-wrap:wrap;margin-top:1px;}
.gd-native-transfer-mini-action{min-height:34px!important;height:34px!important;min-width:0!important;padding:0 12px!important;font-size:${FS_META}!important;border-radius:999px!important;flex:0 0 auto!important;}
.gd-adopt-action-row{display:block!important;margin-top:0;}
@media(max-width:1100px){.gd-native-play-companion-host{max-width:240px!important;} .gd-native-play-companion-host .gd-native-play-companion-action{min-width:150px!important;max-width:220px!important;padding:0 10px!important;font-size:16px!important;} .gd-native-play-companion-host .gd-native-options-action{min-width:126px!important;max-width:148px!important;font-size:16px!important;} .gd-adopt-header .gd-adopt-manage-action,.gd-watch-action-row .gd-watch-action{width:100%!important;}}
.gd-source-facts{display:flex;gap:5px;flex-wrap:wrap;margin-top:5px;max-width:100%;}
.gd-source-fact{font-size:${FS_META};font-weight:650;padding:3px 7px;border-radius:999px;background:color-mix(in srgb,${gx.text} 6.5%,transparent);border:1px solid color-mix(in srgb,${gx.text} 8%,transparent);max-width:min(260px,42vw);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.gd-source-method{background:color-mix(in srgb,${gx.accent} 14%,transparent);border-color:color-mix(in srgb,${gx.accent} 28%,transparent);}
.gamedeck-play-shell .gd-danger-action:focus,
.gamedeck-play-shell .gd-danger-action.gpfocus{filter:saturate(1.15);}

.gd-native-tab-supplement-content{width:100%;box-sizing:border-box;margin:8px 0 14px;padding:12px 16px;border-radius:6px;background:color-mix(in srgb,${gx.ink} 35%,transparent);display:flex;flex-direction:column;gap:10px;}
.gd-native-description{font-size:${FS_META};line-height:1.45;opacity:.82;padding:2px 2px 6px;max-width:1100px;}
.gd-native-detail-line{font-size:${FS_META};line-height:1.35;opacity:.78;padding:2px 0;}

.gd-steam-context{
  width:100%;box-sizing:border-box;margin:2px 0 14px;padding:12px 16px;
  border-radius:6px;background:color-mix(in srgb,${gx.ink} 45%,transparent);display:flex;flex-direction:column;gap:10px;
}
.gd-steam-context-head{display:flex;align-items:center;justify-content:space-between;gap:16px}
.gd-steam-context-head b{font-size:16px}
.gd-steam-context-meta{font-size:${FS_META};opacity:.68;max-width:70vw;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gd-steam-context-actions,.gd-steam-context-links{display:flex!important;gap:7px;align-items:center}
.gd-steam-context-button{min-width:0!important;width:auto!important;height:38px!important;padding:0 12px!important;font-size:${FS_META}!important}
.gd-steam-shots{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}
.gd-steam-shot{aspect-ratio:16/9;overflow:hidden;border-radius:5px;background:color-mix(in srgb,${gx.text} 5%,transparent)}
.gd-steam-shot img{width:100%;height:100%;object-fit:cover;display:block}
.gd-steam-context-grid{display:grid;grid-template-columns:minmax(0,2fr) minmax(220px,1fr);gap:10px}
.gd-steam-context-block{min-width:0;padding:10px;border-radius:5px;background:color-mix(in srgb,${gx.text} 4.5%,transparent)}
.gd-steam-context-title{font-size:${FS_META};font-weight:700;display:flex;align-items:center;gap:7px;margin-bottom:7px}
.gd-steam-news-list{display:flex!important;flex-direction:column;gap:5px}
.gd-steam-news{width:100%!important;min-height:0!important;height:auto!important;padding:8px 10px!important;text-align:left!important}
.gd-steam-news>div{width:100%;min-width:0}
.gd-steam-news b{display:block;font-size:${FS_META};white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.gd-steam-news span{display:block;font-size:${FS_META};opacity:.60;margin-top:1px}
.gd-steam-news p{font-size:${FS_META};line-height:1.28;opacity:.70;margin:4px 0 0;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.gd-steam-stat-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:6px 2px;border-bottom:1px solid color-mix(in srgb,${gx.text} 7%,transparent);font-size:${FS_META}}
.gd-steam-community .gd-steam-context-links{margin-top:9px;flex-wrap:wrap}
.gd-steam-muted{font-size:${FS_META};opacity:.58;padding:5px 0}
@media (max-width: 900px){
  .gd-native-tab-supplement-content{padding:10px;}
  .gd-steam-context-grid{grid-template-columns:1fr;}
  .gd-action-row{flex-wrap:wrap;}
  .gd-primary-action{flex:1 1 220px!important;max-width:100%;}
  .gd-secondary-action{flex:0 1 auto!important;}
  .gd-subline{max-width:62vw;}
}
@media (max-width: 620px){
  .gd-native-play-companion-host{margin-left:4px!important;max-width:200px!important;}
  .gd-native-play-companion-host .gd-native-play-companion-action{min-width:122px!important;max-width:190px!important;padding:0 7px!important;font-size:${FS_META}!important;}
  .gd-native-play-companion-host .gd-native-options-action{min-width:105px!important;max-width:124px!important;padding:0 7px!important;font-size:${FS_META}!important;}
  .gd-native-installed-version{display:none;}
  .gd-steam-context-head{align-items:flex-start;flex-direction:column;}
  .gd-steam-shots{grid-template-columns:1fr 1fr;}
  .gd-steam-shots .gd-steam-shot:nth-child(3){display:none;}
  .gd-header-row{align-items:flex-start;}
  .gd-action-row{display:grid!important;grid-template-columns:1fr 1fr;}
  .gd-primary-action{grid-column:1 / -1;width:100%!important;}
  .gd-transfer-actions .gd-secondary-action{width:100%!important;}
  .gd-icon-action{width:100%!important;min-width:0!important;}
  .gd-subline{white-space:normal;max-width:100%;}
}.gd-native-play-companion-host .gd-native-options-icon-action{min-width:46px!important;max-width:46px!important;width:46px!important;height:44px!important;padding:0!important;font-size:16px!important;}
${NATIVE_CONTEXT_CSS}
`;
