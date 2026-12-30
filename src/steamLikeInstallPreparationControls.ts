import { METHOD_CHOICE_CSS } from './steamLikeMethodChoiceStyles';
import { gx } from './core/gdLook';
/** Native selector geometry, focus feedback and palette, scoped to preparation. */
export const INSTALL_PREPARATION_CONTROLS_CSS = `
[data-gd-install-step=confirm] .gd-method-transport-row{grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:12px}
[data-gd-install-step=confirm] .gd-method-transport-row button{font-size:16px!important;min-width:0!important;width:100%!important;min-height:42px!important;padding:8px!important;white-space:normal!important;overflow-wrap:break-word}
[data-gd-install-step=confirm] .gd-location-heading{display:flex;align-items:center;justify-content:space-between;gap:12px}
[data-gd-install-step=confirm] .gd-location-heading .gd-section-label{flex:1;min-width:0}
[data-gd-install-step=confirm] .gd-location-heading>.gd-location-card{position:relative!important;flex:0 0 40px;width:40px!important;min-width:40px!important;min-height:40px!important;padding:8px!important;display:flex!important;justify-content:center;gap:0}
[data-gd-install-step=confirm] .gd-location-icon{width:20px;height:20px;font-size:16px;background:none}
[data-gd-install-step=confirm] .gd-method-list button,[data-gd-install-step=confirm] .gd-location-selector button{width:100%;min-height:48px!important;font-size:16px!important;white-space:normal!important;height:auto!important;overflow-wrap:break-word}
[data-gd-install-step=confirm] .gd-method-list button,[data-gd-install-step=confirm] .gd-location-selector button{background:color-mix(in srgb,var(--gd-dialog-panel) 86%,var(--gd-dialog-ink))!important;color:var(--gd-dialog-ink)!important;border:1px solid color-mix(in srgb,var(--gd-dialog-ink) 20%,transparent)!important;border-radius:9px!important}
[data-gd-install-step=confirm] button.gpfocus,[data-gd-install-step=confirm] button:focus-visible{box-shadow:${gx.ring}!important;outline:none!important}
[data-gd-install-step=confirm] .gd-primary-install.gpfocus{box-shadow:${gx.ringArt}!important;outline:none!important;transform:scale(1.03)!important}
[data-gd-install-step=confirm] .gd-location-summary.gpfocus{box-shadow:${gx.ring};outline:none}
[data-gd-install-step=confirm] .gd-install-art-meta>span,[data-gd-install-step=confirm] .gd-location-icon{color:${gx.accent}}
[data-gd-install-step=confirm] .gd-overview-badge{color:${gx.accent};background:color-mix(in srgb,${gx.accent} 10%,transparent);border-color:color-mix(in srgb,${gx.accent} 35%,transparent)}
[data-gd-install-step=confirm] .gd-install-meta-state,[data-gd-install-step=confirm] .gd-install-note{color:var(--gd-dialog-ink);opacity:.7}
.gd-install-layout .gd-location-bar{height:6px;border-radius:var(--cx-radius,3px);background:${gx.line};overflow:hidden}.gd-install-layout .gd-location-bar>span{display:block;height:100%;background:${gx.accent}}.gd-install-layout .gd-location-bar[data-short]>span{background:${gx.error}}
${METHOD_CHOICE_CSS}
`;
