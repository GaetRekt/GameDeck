import { INSTALL_RESPONSIVE_CSS } from './core/installResponsiveStyles';
import { INSTALL_PREPARATION_CSS } from './steamLikeInstallPreparationStyles';
import { INSTALL_RELEASE_CSS } from './core/installReleaseStyles';
import { gx } from './core/gdLook';
/** Shared source/confirmation/details geometry, scoped to owned dialogs only. */
export const INSTALL_POLISH_CSS = `
.gd-install-modal>.DialogContent{background:transparent!important;border-color:transparent!important;box-shadow:none!important}
.gd-install-layout{--gd-fs-meta:16px;--gd-fs-body:18px;--gd-dialog-ink:var(--gamedeck-color,${gx.text});--gd-dialog-accent:${gx.accent};--gd-dialog-panel:var(--gamedeck-surface,color-mix(in srgb,color-mix(in srgb,${gx.text} 12%,${gx.ink}) 75%,color-mix(in srgb,${gx.text} 4%,${gx.ink})));background:var(--gd-dialog-panel);color:var(--gd-dialog-ink)}
.gd-install-layout .gd-install-shell{grid-template-columns:190px minmax(0,1fr)}
.gd-install-layout-source .gd-install-shell{grid-template-columns:180px minmax(0,1fr)}
.gd-install-layout .gd-install-cover-frame{width:min(100%,148px);border-radius:10px}
.gd-install-layout .gd-install-cover-frame img{object-fit:contain;background:color-mix(in srgb,var(--gd-dialog-panel) 85%,transparent)}
.gd-install-layout .gd-install-main,.gd-install-layout .gd-install-header,.gd-install-layout .gd-install-footer{background:transparent}
.gd-install-layout .gd-install-art{border-color:color-mix(in srgb,currentColor 12%,transparent);padding:22px 14px;gap:14px;justify-content:flex-start}
.gd-install-layout .gd-install-header{padding:16px 22px 12px}
.gd-install-layout .gd-install-step{display:block;font-size:var(--gd-fs-meta,16px);letter-spacing:.01em;color:${gx.accent};margin-bottom:8px;font-weight:600}
.gd-install-layout .gd-install-header h2{font-size:24px;line-height:1.2}
.gd-install-layout .gd-install-header h2,.gd-install-layout .gd-release-title,.gd-install-layout .gd-overview-fact-value,.gd-install-layout .gd-section-label,.gd-install-layout .gd-source-picker-title,.gd-install-layout .gd-location-top{color:var(--gd-dialog-ink)}
.gd-install-layout .gd-install-muted,.gd-install-layout .gd-overview-fact-label,.gd-install-layout .gd-release-fact-label,.gd-install-layout .gd-release-subtitle,.gd-install-layout .gd-install-header p{color:var(--gd-dialog-ink);opacity:.7}
.gd-install-layout .gd-overview-grid{grid-template-columns:repeat(3,minmax(0,1fr));gap:4px 12px;padding:8px;border:1px solid color-mix(in srgb,currentColor 10%,transparent);border-radius:10px;background:color-mix(in srgb,currentColor 3%,transparent)}
.gd-install-layout .gd-overview-fact{min-height:0;padding:6px;grid-template-columns:20px minmax(0,1fr);gap:7px;background:none;border:0;border-radius:0}
.gd-install-layout .gd-overview-fact-icon{width:20px;height:20px;font-size:16px;background:transparent;color:${gx.accent}}
.gd-install-layout .gd-overview-fact-value,.gd-install-layout .gd-release-fact-value{display:block;white-space:normal;overflow:visible;text-overflow:clip;-webkit-line-clamp:unset;overflow-wrap:break-word;word-break:normal;font-size:var(--gd-fs-meta,16px);line-height:1.45}
.gd-install-layout [data-gd-fact=date] .gd-overview-fact-value{white-space:nowrap}
.gd-install-layout .gd-release-card-inner{padding:12px 14px;gap:10px}
.gd-install-layout .gd-release-facts-primary{grid-template-columns:minmax(0,1.5fr) minmax(90px,.85fr) minmax(80px,.75fr) minmax(0,1fr)}
.gd-install-layout .gd-release-heading{display:grid;grid-template-columns:32px minmax(0,1fr) auto;gap:10px;align-items:start}
.gd-install-layout .gd-release-title-wrap{min-width:0}.gd-install-layout .gd-release-title{font-size:16px;line-height:1.3;white-space:normal}
.gd-install-layout .gd-release-status{flex-shrink:0;max-width:150px;font-size:var(--gd-fs-meta,16px);white-space:normal;text-align:right}
.gd-install-layout .gd-release-tags{gap:5px}.gd-install-layout .gd-release-tags span{font-size:16px;line-height:1.5;white-space:normal;overflow:visible;border:0;background:none;padding:0 10px 0 0}.gd-install-layout .gd-release-tags b{font-weight:500;opacity:.7}
.gd-install-layout .gd-dialog-control{color:var(--gd-dialog-ink)!important;background:color-mix(in srgb,var(--gd-dialog-panel) 85%,var(--gd-dialog-ink))!important}
.gd-install-layout .gd-dialog-control:focus,.gd-install-layout .gd-dialog-control.gpfocus{border-color:${gx.accent}!important;background:color-mix(in srgb,var(--gd-dialog-panel) 75%,${gx.accent})!important;box-shadow:0 0 0 2px var(--gd-dialog-panel)!important}
.gd-install-layout .gd-primary-install{background:${gx.accent}!important;color:${gx.onAccent}!important;box-shadow:none!important;transition:transform calc(.12s * var(--cx-motion,1)),background-color calc(.12s * var(--cx-motion,1))}
.gd-install-layout .gd-primary-install:focus,.gd-install-layout .gd-primary-install.gpfocus{background:${gx.accent}!important;box-shadow:${gx.ringArt}!important;transform:scale(1.03)!important}
.gd-install-layout :has(>.gd-dialog-control.gpfocus:not(.gd-primary-install))>.gd-primary-install{background:color-mix(in srgb,${gx.accent} 22%,var(--gd-dialog-panel))!important;color:${gx.accent}!important}
.gd-install-layout .gd-location-stable-controls{display:flex!important;flex-direction:column;gap:8px}
.gd-install-layout .gd-location-stable-controls>.gd-location-card{display:flex!important;align-items:center;gap:8px;flex:0 0 auto!important;width:100%!important;min-height:36px!important;padding:7px 10px!important;font-size:var(--gd-fs-meta,16px)!important}
.gd-install-layout .gd-location-stable-controls>:last-child{flex:0 0 auto!important;width:100%;min-width:0!important}
.gd-install-layout .gd-location-stable-controls button{white-space:normal!important;overflow-wrap:break-word;height:auto!important}
.gd-install-layout .gd-location-selector button{width:100%!important;min-width:0!important;white-space:normal!important;min-height:40px!important;height:auto!important;font-size:var(--gd-fs-meta,16px)!important;background:color-mix(in srgb,var(--gd-dialog-panel) 85%,var(--gd-dialog-ink))!important;color:var(--gd-dialog-ink)!important;border-radius:8px!important}
.gd-install-layout .gd-release-selected{border-color:${gx.accent}!important;box-shadow:inset 3px 0 0 ${gx.accent}!important}
.gd-install-layout .gd-release-card,.gd-install-layout .gd-method-card{background:color-mix(in srgb,var(--gd-dialog-panel) 96%,var(--gd-dialog-ink))!important;border:1px solid color-mix(in srgb,currentColor 15%,transparent)!important}
.gd-install-layout .gd-release-card.gpfocus,.gd-install-layout .gd-method-card.gpfocus,.gd-install-layout .gd-method-selected,.gd-install-layout .gd-release-selected{background:color-mix(in srgb,var(--gd-dialog-panel) 82%,${gx.accent})!important;border-color:${gx.accent}!important}
.gd-install-layout .gd-location-summary.gpfocus{box-shadow:${gx.ring};outline:none}
.gd-install-layout .gd-location-summary{padding:12px;border:1px solid color-mix(in srgb,currentColor 14%,transparent);border-radius:10px;display:flex;flex-direction:column;gap:7px}
.gd-install-layout .gd-location-summary strong{font-size:var(--gd-fs-meta,16px)}.gd-install-layout .gd-location-path{font-size:var(--gd-fs-meta,16px);line-height:1.5;overflow-wrap:break-word;opacity:.75}
.gd-install-layout .gd-location-storage{display:flex;justify-content:space-between;gap:12px;font-size:var(--gd-fs-meta,16px);flex-wrap:wrap}
.gd-install-layout .gd-install-details-grid,.gd-install-layout .gd-install-details-full-grid{display:block}
.gd-install-layout .gd-install-detail-cell{padding:10px 12px;border-radius:9px;background:color-mix(in srgb,currentColor 5%,transparent);min-width:0;border:1px solid color-mix(in srgb,currentColor 10%,transparent)}
.gd-install-layout .gd-install-detail-cell.gpfocus{box-shadow:inset 0 0 0 3px ${gx.accent};outline:none}
.gd-install-details-layout{display:flex!important;flex-direction:column!important}
.gd-install-details-layout .gd-install-details-body{flex:1;min-height:0}.gd-install-details-layout .gd-install-footer{margin-top:auto}

.gd-install-layout .gd-install-body{scrollbar-gutter:stable;gap:12px;padding-bottom:24px}
.gd-install-layout .gd-release-card{min-height:0!important;border-radius:10px!important}.gd-install-layout .gd-release-card-inner{min-height:0;padding:10px 12px;gap:7px}
.gd-install-layout .gd-release-provider-mark{width:30px;height:30px;border-radius:9px;display:grid;place-items:center;font-size:16px;font-weight:800;color:${gx.accent};background:color-mix(in srgb,${gx.accent} 14%,transparent)}
.gd-install-layout .gd-release-facts-primary .gd-release-fact{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 7px}.gd-install-layout .gd-release-facts-primary{padding-top:6px;border-top:1px solid color-mix(in srgb,currentColor 8%,transparent)}
.gd-install-prepare-grid{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(240px,.9fr);gap:16px;align-items:start}.gd-install-prepare-update{grid-template-columns:1fr}.gd-install-prepare-methods,.gd-install-prepare-location{min-width:0}
.gd-install-prepare-grid>.gd-install-prepare-methods,.gd-install-prepare-grid>.gd-install-prepare-location{padding:12px;border:1px solid color-mix(in srgb,currentColor 10%,transparent);border-radius:10px;background:color-mix(in srgb,currentColor 3%,transparent)}
.gd-install-layout .gd-section-label{font-size:var(--gd-fs-meta,16px);line-height:1.3;margin-bottom:4px}.gd-install-layout .gd-method-card{font-size:var(--gd-fs-meta,16px)!important;padding:10px!important}.gd-install-layout .gd-method-card>span{font-size:var(--gd-fs-meta,16px);line-height:1.4}
.gd-install-layout .gd-location-icon{width:24px;height:24px;flex-shrink:0;font-size:16px;border-radius:6px}.gd-install-layout .gd-location-summary{padding:10px;gap:8px;background:color-mix(in srgb,currentColor 3%,transparent)}
.gd-install-layout .gd-location-selector button.gpfocus{box-shadow:${gx.ring};outline:none}
.gd-install-layout .gd-overview-fact-icon{color:${gx.accent}!important;background:transparent!important}
.gd-install-layout .gd-install-footer-confirm>.gd-dialog-control{font-size:var(--gd-fs-meta,16px)!important;min-height:40px!important}
@media(max-width:1000px){.gd-install-prepare-grid{grid-template-columns:1fr}.gd-install-layout .gd-release-heading{grid-template-columns:28px minmax(0,1fr)}.gd-install-layout .gd-release-status{grid-column:2;text-align:left}}

@media(max-width:900px){.gd-install-layout .gd-install-shell,.gd-install-layout-source .gd-install-shell{grid-template-columns:150px minmax(0,1fr)}.gd-install-layout .gd-overview-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.gd-install-layout .gd-release-facts-primary{grid-template-columns:repeat(2,minmax(0,1fr))}.gd-install-layout .gd-install-cover-frame{width:min(100%,118px)}}
@media(max-width:650px){.gd-install-layout .gd-install-shell,.gd-install-layout-source .gd-install-shell{grid-template-columns:110px minmax(0,1fr)}.gd-install-layout .gd-overview-grid{grid-template-columns:1fr}.gd-install-layout .gd-release-heading{flex-wrap:wrap}.gd-install-layout .gd-release-status{text-align:left;max-width:none}}
${INSTALL_PREPARATION_CSS}
${INSTALL_RELEASE_CSS}
${INSTALL_RESPONSIVE_CSS}
`;
