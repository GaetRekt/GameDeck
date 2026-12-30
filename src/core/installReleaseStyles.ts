import { gx } from './gdLook';
/** Only the source step: keep Steam, confirmation and other plugins untouched. */
// .gd-install-layout-source .gd-install-art-meta>strong…: 15 px left on the television
// @media(max-height:560px): At 16 px, a wide font must still fit 800×500
export const INSTALL_RELEASE_CSS = `
.gd-install-layout-source .gd-install-art{justify-content:center}
.gd-install-layout-source .gd-install-art-meta>span{color:${gx.accent}}
.gd-install-layout-source .gd-install-art-meta>strong,.gd-install-layout-source .gd-install-art-meta>small{color:var(--gd-dialog-ink)}
.gd-install-layout-source .gd-install-footer,.gd-install-layout-source .gd-install-footer-secondary{gap:12px}
.gd-install-layout-source .gd-edition-version[data-gd-version-known=false]>strong{font-size:var(--gd-fs-meta,16px);font-weight:500;opacity:.7}

.gd-install-layout-source .gd-source-picker{width:100%;max-width:none;margin:0}
.gd-install-layout-source .gd-edition-card{position:relative!important;min-width:0!important;text-align:left!important;border-radius:10px!important;color:var(--gd-dialog-ink)!important}
.gd-install-layout-source .gd-edition-card[aria-disabled=true]{opacity:1!important;border-style:dashed!important}
.gd-install-layout-source .gd-edition-card[aria-disabled=true] .gd-edition-notes{opacity:1;font-size:var(--gd-fs-meta,16px)}
.gd-install-layout-source .gd-edition-inner{padding:12px 14px;gap:10px;min-height:0}
.gd-install-layout-source .gd-edition-heading{display:grid;grid-template-columns:34px minmax(0,1fr) auto;gap:10px;align-items:start}
.gd-install-layout-source .gd-edition-identity{min-width:0;display:flex;flex-direction:column;gap:3px}
.gd-install-layout-source .gd-release-provider-mark{width:34px;height:34px;border-radius:8px}
.gd-install-layout-source .gd-edition-provider{display:flex;flex-wrap:wrap;align-items:center;gap:5px 9px;font-size:var(--gd-fs-body,18px);font-weight:650;line-height:1.3}
.gd-install-layout-source .gd-edition-recommendation{font-size:var(--gd-fs-meta,16px);font-weight:700;color:${gx.accent};border:1px solid color-mix(in srgb,${gx.accent} 32%,transparent);border-radius:4px;padding:1px 5px}
.gd-install-layout-source .gd-edition-version{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 8px;line-height:1.25}
.gd-install-layout-source .gd-edition-version>span{font-size:var(--gd-fs-meta,16px);opacity:.7}.gd-install-layout-source .gd-edition-version>strong{font-size:18px;font-weight:750;overflow-wrap:break-word}
.gd-install-layout-source .gd-edition-name{font-size:var(--gd-fs-meta,16px);line-height:1.35;font-weight:600;overflow-wrap:break-word}
.gd-install-layout-source .gd-edition-subtitle{font-size:var(--gd-fs-meta,16px);opacity:.7;line-height:1.3;overflow-wrap:break-word}
.gd-install-layout-source .gd-edition-selection{display:flex;align-items:center;gap:6px;font-size:var(--gd-fs-meta,16px);line-height:1.3;max-width:125px;text-align:right}.gd-install-layout-source .gd-edition-selection svg{flex:none;width:13px;color:${gx.accent}}
.gd-install-layout-source .gd-edition-card:not([aria-pressed=true]) .gd-edition-selection svg{opacity:.3}
.gd-install-layout-source .gd-edition-facts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px 14px;border-top:1px solid color-mix(in srgb,currentColor 10%,transparent);padding-top:9px}
.gd-install-layout-source .gd-edition-fact{min-width:0;display:flex;flex-direction:column;gap:2px;line-height:1.3}.gd-install-layout-source .gd-edition-fact>span{font-size:var(--gd-fs-meta,16px);opacity:.65}.gd-install-layout-source .gd-edition-fact>strong{font-size:var(--gd-fs-meta,16px);font-weight:550;overflow-wrap:break-word}
.gd-install-layout-source .gd-edition-notes{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:var(--gd-fs-meta,16px);line-height:1.3;opacity:.8}.gd-install-layout-source .gd-edition-current{color:${gx.accent};font-weight:650}
.gd-install-layout-source .gd-edition-current-line{font-size:var(--gd-fs-meta,16px);line-height:1.4;opacity:.8}.gd-install-layout-source .gd-edition-current-line strong{overflow-wrap:break-word}
.gd-install-layout-source .gd-edition-card:focus,.gd-install-layout-source .gd-edition-card.gpfocus{box-shadow:${gx.ring}!important;outline:none!important}
.gd-install-layout-source .gd-install-art-meta>strong,.gd-install-layout-source .gd-install-header p{font-size:var(--gd-fs-meta,16px)!important}
@media(max-width:900px){.gd-install-layout-source .gd-edition-heading{grid-template-columns:28px minmax(0,1fr) auto;gap:8px}.gd-install-layout-source .gd-release-provider-mark{width:28px;height:28px}.gd-install-layout-source .gd-edition-selection>span{max-width:85px}}
@media(max-width:650px){.gd-install-layout-source .gd-edition-heading{grid-template-columns:24px minmax(0,1fr)}.gd-install-layout-source .gd-release-provider-mark{width:24px;height:24px}.gd-install-layout-source .gd-edition-selection{grid-column:2;max-width:none;text-align:left}.gd-install-layout-source .gd-edition-facts{grid-template-columns:repeat(2,minmax(0,1fr))}.gd-install-layout-source .gd-edition-inner{padding:10px}.gd-install-layout-source .gd-edition-version>strong{font-size:16px}}
@media(max-height:560px){.gd-install-layout-source .gd-install-header{padding:10px 18px 8px}.gd-install-layout-source .gd-install-header h2{font-size:20px}.gd-install-layout-source .gd-install-header p{font-size:var(--gd-fs-meta,16px)}.gd-install-layout-source .gd-install-footer{padding:7px 18px}.gd-install-layout-source .gd-edition-inner{padding:10px 12px;gap:7px}.gd-install-layout-source .gd-edition-facts{padding-top:7px;gap:5px 10px}}
@media(max-height:600px){.gd-install-layout-source .gd-edition-fact{gap:0;line-height:1.15}.gd-install-layout-source .gd-edition-name,.gd-install-layout-source .gd-edition-subtitle,.gd-install-layout-source .gd-edition-notes{line-height:1.18}.gd-install-layout-source .gd-edition-current-line{line-height:1.2}.gd-install-layout-source .gd-edition-name{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}.gd-install-layout-source .gd-edition-subtitle,.gd-install-layout-source .gd-edition-current-line{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:1;overflow:hidden}}
@media(max-height:560px){.gd-install-layout-source .gd-edition-inner{padding:8px 12px;gap:4px}.gd-install-layout-source .gd-edition-facts{padding-top:4px;gap:2px 10px}.gd-install-layout-source .gd-edition-fact>:last-child{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:1;overflow:hidden}}
.gd-install-layout .gd-filter-toggle{display:inline-flex!important;align-items:center;gap:8px}
`;
