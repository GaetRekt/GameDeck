import { INSTALL_PREPARATION_CONTROLS_CSS } from './steamLikeInstallPreparationControls'; import { gx } from './core/gdLook';
/** The preparation step at 16 px and more, on the console's ink without gradient, in
 * one column — the game, what it takes and where it goes, two folds, one main button. It fits a 1920×1080 screen and a
 * 1000×562 one with the folds closed; an open fold scrolls inside the window, the
 * main button stays in view. The window is as tall as its content, never taller than the screen. */
const C = '[data-gd-install-step=confirm]';
export const INSTALL_PREPARATION_CSS = `${C}{--gd-fs-meta:16px;--gd-fs-body:18px}
.gd-install-modal ${C}{height:auto!important;max-height:calc(100vh - 64px)!important;display:flex!important;flex-direction:column;background:var(--gd-dialog-panel)!important}
${C} .gd-install-shell{display:flex!important;flex-direction:column;flex:1 1 auto;min-height:0;height:auto}
${C} .gd-install-art{flex:none;display:flex;flex-direction:row;align-items:center;justify-content:flex-start;gap:16px;padding:24px 24px 16px;background:none;border:0;overflow:visible}
${C} .gd-install-art:before,${C} .gd-install-art:after,${C} .gd-install-art-glass{display:none}
${C} .gd-install-identity{display:grid;grid-template-columns:72px minmax(0,1fr);gap:16px;align-items:center;width:100%;min-width:0}
${C} .gd-install-cover-frame{width:72px;border-radius:8px;box-shadow:none}
${C} .gd-install-cover-frame[data-gd-art-shape=landscape]{aspect-ratio:16/9}
${C} .gd-install-cover-frame img{object-fit:cover}
${C} .gd-install-cover-placeholder span{display:none}${C} .gd-install-cover-placeholder svg{font-size:24px}
${C} .gd-install-art-meta{align-items:flex-start;text-align:left;padding:0;gap:4px}
${C} .gd-install-art-meta>span{font-size:16px;font-weight:500;color:var(--gd-dialog-ink);opacity:.65}
${C} .gd-install-art-meta>strong{color:var(--gd-dialog-ink);font-size:24px;font-weight:600;line-height:1.25}
${C} .gd-install-art-meta>small{color:var(--gd-dialog-ink);opacity:.7;font-size:16px;line-height:1.4}
${C} .gd-install-main{flex:1 1 auto;min-height:0;background:none}
${C} .gd-install-header{padding:0 24px 8px;border:0;background:none}${C} .gd-install-header:not(:has(p,.gd-live-release-status)){display:none}
${C} .gd-install-header h2{display:none}${C} .gd-install-step{display:none}
${C} .gd-install-header p,${C} .gd-live-release-status{font-size:16px;line-height:1.4;margin:0;color:var(--gd-dialog-ink);opacity:.75}
${C} .gd-install-body{flex:1 1 auto;min-height:0;gap:12px;padding:8px 24px 16px;scrollbar-gutter:auto}
.gd-install-proton{flex:none;display:flex;flex-direction:column;gap:6px;padding:10px 16px;border:1px solid color-mix(in srgb,var(--gd-dialog-ink) 10%,transparent);border-radius:12px}.gd-install-proton-line{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;font-size:16px;line-height:1.35}.gd-install-proton-line span{opacity:.7;min-width:150px}.gd-install-proton-line strong{font-weight:600;overflow-wrap:break-word;min-width:0}.gd-install-proton-line[data-warn] strong{color:var(--cx-warn,currentColor)}
.gd-preparation-plan{flex:none;display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:0;border:1px solid color-mix(in srgb,var(--gd-dialog-ink) 10%,transparent);border-radius:12px;overflow:hidden}
.gd-preparation-volume{display:flex;gap:12px;align-items:center;min-width:0;padding:12px 16px}.gd-preparation-volume+.gd-preparation-volume{border-left:1px solid color-mix(in srgb,var(--gd-dialog-ink) 10%,transparent)}
.gd-preparation-volume>svg{flex:none;font-size:20px;color:${gx.accent}}
.gd-preparation-volume>div{display:flex;flex-direction:column;gap:4px;min-width:0}
.gd-preparation-volume span{font-size:16px;line-height:1.3;opacity:.7;overflow-wrap:break-word}
.gd-preparation-volume strong{font-size:22px;font-weight:600;line-height:1.25;overflow-wrap:break-word;font-variant-numeric:tabular-nums}
.gd-preparation-volume strong[data-gd-size-known=false]{font-size:18px;font-weight:500;opacity:.8}
.gd-preparation-volume[data-short] strong{color:${gx.error}}
${C} .gd-install-fold{display:flex;flex-direction:column;gap:12px;flex:none}
${C} .gd-install-fold-toggle{display:flex!important;align-items:center;justify-content:flex-start!important;gap:12px;width:100%!important;min-height:52px!important;padding:12px 16px!important;font-size:18px!important;font-weight:500;text-align:left;background:color-mix(in srgb,var(--gd-dialog-ink) 6%,transparent)!important;border:1px solid color-mix(in srgb,var(--gd-dialog-ink) 10%,transparent)!important;border-radius:10px!important}
${C} .gd-install-fold-toggle>svg{flex:none;font-size:16px;color:${gx.accent}}
${C} .gd-install-fold-toggle[aria-expanded=true]{border-color:color-mix(in srgb,${gx.accent} 45%,transparent)!important}
${C} .gd-install-fold-body{display:flex;flex-direction:column;gap:12px;padding:0 0 4px}
${C} .gd-install-other-versions,${C} .gd-install-sheet{align-self:flex-start;width:auto!important;min-width:0!important;min-height:48px!important;padding:8px 16px!important;font-size:16px!important}
${C} .gd-install-prepare-grid{flex:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;align-items:start}
${C} .gd-install-prepare-update{grid-template-columns:1fr}
${C} .gd-install-prepare-grid>div{padding:16px;min-width:0;border-radius:12px;border:1px solid color-mix(in srgb,var(--gd-dialog-ink) 10%,transparent);background:none}
${C} .gd-install-choice-block{gap:8px}
${C} .gd-install-method-selected{display:flex;gap:12px;align-items:center;padding:12px;border-radius:10px;color:var(--gd-dialog-ink);background:color-mix(in srgb,var(--gd-dialog-ink) 5%,transparent);border:0}
.gd-method-summary-icon{display:grid;place-items:center;flex-shrink:0;width:32px;height:32px;border-radius:8px;color:${gx.accent};font-size:16px}.gd-install-method-selected>div{min-width:0;display:flex;flex-direction:column;gap:4px}.gd-install-method-selected strong{font-size:16px;line-height:1.35;overflow-wrap:break-word}.gd-install-method-selected>div>span{font-size:16px;line-height:1.4;font-weight:400;opacity:.75}
${C} .gd-section-label{min-height:32px;display:flex;align-items:center;font-size:18px;font-weight:500;line-height:1.3;margin:0;gap:8px}
${C} .gd-section-label>svg{color:${gx.accent};flex-shrink:0;font-size:16px}
${C} .gd-method-header>span{flex:1;min-width:0}
${C} .gd-method-refresh{margin-left:auto;flex:none;width:44px}${C} .gd-method-phone{flex:none}${C} .gd-method-phone>.gd-dialog-control{width:auto!important;min-width:0!important;min-height:44px!important;height:44px!important;padding:0 12px!important;white-space:nowrap}
${C} .gd-method-refresh>.gd-dialog-control{width:44px!important;min-width:44px!important;max-width:44px!important;min-height:44px!important;height:44px!important;padding:0!important;display:flex!important;align-items:center;justify-content:center}
${C} .gd-method-description,${C} .gd-location-path,${C} .gd-location-storage,${C} .gd-install-muted,${C} .gd-install-note,${C} .gd-install-meta-state,${C} .gd-install-warning{font-size:16px;line-height:1.45;overflow-wrap:break-word}
${C} .gd-location-summary{margin-top:0;padding:12px;gap:8px}${C} .gd-location-storage{gap:4px 12px}
${C} .gd-install-overview{gap:8px}
.gd-preparation-facts{min-width:0}
${C} .gd-overview-grid{grid-template-columns:repeat(auto-fill,minmax(220px,1fr));padding:12px;gap:12px 16px;border-radius:12px;background:none;border:1px solid color-mix(in srgb,var(--gd-dialog-ink) 10%,transparent)}
${C} .gd-overview-fact{box-sizing:border-box;grid-template-columns:20px minmax(0,1fr);padding:0;gap:8px;min-height:0;align-items:start}
${C} .gd-overview-fact-icon{width:20px;height:20px;font-size:16px;margin-top:2px}
${C} .gd-overview-fact-label,${C} .gd-overview-fact-value{font-size:16px;line-height:1.4;overflow-wrap:break-word}${C} .gd-overview-fact-value{margin-top:2px}
${C} .gd-overview-badge{font-size:16px;text-transform:none;letter-spacing:0}
${C} .gd-install-footer-confirm{display:flex!important;flex-direction:row!important;padding:16px 24px 24px;gap:12px;border:0;background:none}
${C} .gd-install-footer-confirm>.gd-dialog-control{flex:1 1 auto;width:100%!important;min-width:0!important;min-height:56px!important;font-size:20px!important;font-weight:600;padding:12px 24px!important;justify-content:center}
${C} .gd-primary-install{color:${gx.onAccent}!important;box-shadow:none!important}
${C} .gd-primary-install.gpfocus,${C} .gd-primary-install:focus-visible,${C} .gd-primary-install:focus{background:${gx.accent}!important;color:${gx.onAccent}!important;box-shadow:${gx.ringArt}!important;transform:scale(1.03)!important}
${C} .gd-install-footer-confirm:has(>.gpfocus:not(.gd-primary-install))>.gd-primary-install{background:color-mix(in srgb,${gx.accent} 22%,var(--gd-dialog-panel))!important;color:${gx.accent}!important}
${INSTALL_PREPARATION_CONTROLS_CSS}
@media(max-width:900px){${C} .gd-install-prepare-grid{grid-template-columns:1fr}}
@media(max-height:650px){${C} .gd-install-art{padding:16px 24px 12px}${C} .gd-install-identity{grid-template-columns:56px minmax(0,1fr)}${C} .gd-install-cover-frame{width:56px}${C} .gd-install-art-meta>strong{font-size:22px}${C} .gd-install-art-meta>span{display:none}${C} .gd-install-footer-confirm{padding:12px 24px 16px}${C} .gd-install-footer-confirm>.gd-dialog-control{min-height:52px!important}${C} .gd-install-body{padding:4px 24px 12px}}
@media(max-width:640px){${C} .gd-install-art,${C} .gd-install-body{padding-left:16px;padding-right:16px}${C} .gd-install-footer-confirm{padding-left:16px;padding-right:16px}.gd-preparation-volume+.gd-preparation-volume{border-left:0;border-top:1px solid color-mix(in srgb,var(--gd-dialog-ink) 10%,transparent)}}
`;
