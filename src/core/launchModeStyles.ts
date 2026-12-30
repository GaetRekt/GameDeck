import { gx } from './gdLook';
/** Steam ModalRoot is a viewport overlay; DialogContent is the themed card. */
// .gd-launch-mode-choices>.gd-launch-mode-choice:last-child:nth-child…: An odd last choice (Black Ops II: Multijoueur, Zombies,
//   Connexion) takes the whole row instead of leaving a hole.
export const LAUNCH_MODE_CSS=`
.gd-launch-mode-modal{position:relative!important;inset:auto!important;width:100%!important;height:100%!important;min-width:0!important;max-width:none!important;max-height:none!important;margin:0!important;padding:0!important;transform:none!important;overflow:visible!important;box-sizing:border-box!important;align-items:center!important;justify-content:center!important}
.gd-launch-mode-modal>.DialogContent{box-sizing:border-box!important;flex:none!important;width:min(680px,calc(100vw - 48px))!important;min-width:0!important;max-width:calc(100vw - 48px)!important;max-height:calc(100vh - 88px)!important;margin:0!important;padding:24px!important;overflow:auto!important}
.gd-launch-mode-modal .DialogContent_InnerWidth{width:100%;min-width:0}
.gd-launch-mode-dialog{min-width:0;overflow-wrap:break-word}
.gd-launch-mode-choices{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:12px;margin:20px 0}
.gd-launch-mode-dialog button[role=button]{min-width:0;max-width:100%;white-space:normal}
.gd-launch-mode-dialog button.gd-launch-mode-choice[role=button]{display:flex!important;align-items:center!important;justify-content:flex-start!important;gap:14px!important;width:100%;min-height:82px;padding:16px}
.gd-launch-mode-choice svg{flex:0 0 auto;font-size:24px}.gd-launch-mode-choice strong{font-size:18px;text-align:left}
.gd-launch-mode-choices>.gd-launch-mode-choice:last-child:nth-child(odd){grid-column:1/-1}
.gd-launch-mode-dialog button[role=button]:is(:focus,.gpfocus){box-shadow:inset 0 0 0 3px var(--cx-accent,currentColor);outline:none}
.gd-launch-mode-dialog button[role=button]:focus:not(.gpfocus){outline-width:3px;background:color-mix(in srgb,currentColor 24%,transparent)}
.gd-launch-mode-dialog[data-gd-bare]:not(:has(.gpfocus,button:focus)) .gd-launch-mode-choices .gd-launch-mode-choice[data-gd-preferred]{background:${gx.paper}!important;color:${gx.ink}!important}
.gd-launch-mode-cancel{width:100%;margin-top:12px}
@media(max-height:520px){.gd-launch-mode-modal>.DialogContent{padding:16px!important}.gd-launch-mode-dialog p{margin:8px 0}.gd-launch-mode-choices{margin:12px 0}.gd-launch-mode-dialog button.gd-launch-mode-choice[role=button]{min-height:64px;padding:12px}.gd-launch-mode-cancel{margin-top:8px}}
`;
