import { gx } from './gdLook';
/** Narrow dialogs retain all facts in a scroll fallback and keep actions reachable. */
export const INSTALL_RESPONSIVE_CSS = `
@media(max-width:760px){
 .gd-install-layout-source .gd-install-shell{grid-template-columns:minmax(0,1fr)}
 .gd-install-layout-source .gd-install-art{display:none!important}
}
@media(max-height:560px) and (min-width:560px){
 .gd-install-layout-source .gd-install-footer-source{display:grid!important;grid-template-columns:minmax(0,1fr);align-items:center}
 .gd-install-layout-source .gd-install-footer-source>.gd-install-footer-secondary{min-width:0}
 .gd-install-layout-source .gd-install-header p{display:none}
}
@media(max-width:680px){
 .gd-install-modal .gd-install-layout{width:100%!important;max-width:100%!important}
 .gd-install-layout-source .gd-install-footer-secondary{grid-template-columns:repeat(3,minmax(0,1fr))}
 .gd-install-modal{width:calc(100vw - 24px)!important;max-width:calc(100vw - 24px)!important;height:calc(100vh - 24px)!important;max-height:calc(100vh - 24px)!important}
 .gd-install-modal [data-gd-install-step=confirm]{height:100%!important;max-height:100%!important}
 [data-gd-install-step=confirm] .gd-install-shell{display:flex;flex-direction:column;overflow-y:auto;overscroll-behavior:contain;scroll-padding:12px 0 120px}
 [data-gd-install-step=confirm] .gd-install-art{display:flex!important;flex:none;overflow:visible;border-right:0;border-bottom:1px solid color-mix(in srgb,currentColor 12%,transparent);padding:12px;gap:8px}
 [data-gd-install-step=confirm] .gd-install-main{display:contents!important}
 [data-gd-install-step=confirm] .gd-install-identity{grid-template-columns:42px minmax(0,1fr)}
 [data-gd-install-step=confirm] .gd-install-cover-frame{width:42px}
 [data-gd-install-step=confirm] .gd-overview-grid{grid-template-columns:repeat(3,minmax(0,1fr))}
 [data-gd-install-step=confirm] .gd-install-header{padding:10px 12px}
 [data-gd-install-step=confirm] .gd-install-header h2{font-size:20px}
 [data-gd-install-step=confirm] .gd-install-body{flex:none;overflow:visible;padding:10px 12px}
 [data-gd-install-step=confirm] .gd-install-prepare-grid{grid-template-columns:minmax(0,1fr)}
 [data-gd-install-step=confirm] .gd-install-footer-confirm{position:sticky!important;bottom:0;z-index:4;margin-top:auto;grid-template-columns:repeat(2,minmax(0,1fr))!important;padding:8px 12px;background:var(--gd-dialog-panel);box-shadow:0 -6px 16px color-mix(in srgb,${gx.shade} 13%,transparent)}
 .gd-install-layout-source .gd-install-header{padding:12px}
 .gd-install-layout-source .gd-install-header h2{font-size:20px}
 .gd-install-layout-source .gd-install-header p{font-size:var(--gd-fs-meta,16px)}
 .gd-install-layout-source .gd-install-body{padding:10px 12px}
 .gd-install-layout-source .gd-install-footer{padding:8px 12px}
}
`;
