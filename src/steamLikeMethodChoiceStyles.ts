/** Only GameDeck option contents are styled; Steam owns the popup and controller focus. */
export const METHOD_CHOICE_CSS = `
.gd-method-option{display:flex;align-items:flex-start;gap:10px;box-sizing:border-box;width:100%;max-width:min(540px,calc(100vw - 48px));padding:10px 12px;border:1px solid color-mix(in srgb,currentColor 16%,transparent);border-radius:10px;background:color-mix(in srgb,currentColor 4%,transparent);text-align:left;white-space:normal;line-height:1.35;color:inherit}
.gd-method-option-number{display:grid;place-items:center;flex:0 0 27px;min-height:27px;border:1px solid currentColor;border-radius:8px;font-size:16px;font-weight:700;opacity:.85}
.gd-method-option-copy{display:flex;flex:1;min-width:0;flex-direction:column;gap:5px}
.gd-method-option-copy>strong{display:flex;align-items:flex-start;gap:8px;font-size:16px;line-height:1.35;overflow-wrap:break-word;color:inherit}
.gd-method-option-copy>strong>svg{flex:0 0 15px;width:15px;height:15px;margin-top:2px;opacity:.8}
.gd-method-option-copy>strong>span{min-width:0;flex:1}
.gd-method-option-facts,.gd-method-option-readiness{font-size:var(--gd-fs-meta,16px);line-height:1.45;overflow-wrap:break-word;opacity:.75}
.gd-method-option-readiness{opacity:.9}
.gpfocus .gd-method-option,.gd-method-option:focus-within{border-color:color-mix(in srgb,currentColor 38%,transparent);background:color-mix(in srgb,currentColor 7%,transparent)}
.gd-method-trigger-value{display:block;flex:1;min-width:0;text-align:left}
.gd-method-trigger-value .gd-method-option{max-width:100%;padding:0;align-items:center;border:0;border-radius:0;background:none}
.gd-method-trigger-value .gd-method-option-number{min-height:24px;flex-basis:24px}
.gd-method-trigger-value .gd-method-option-facts,.gd-method-trigger-value .gd-method-option-readiness{display:none}
.gd-method-trigger-value .gd-method-option-copy>strong{font-size:var(--gd-fs-meta,16px);line-height:1.35;font-weight:600}
@media(max-width:560px){.gd-method-option{gap:8px}.gd-method-option-copy>strong{font-size:16px}.gd-method-option-facts,.gd-method-option-readiness{font-size:16px}}
`;
