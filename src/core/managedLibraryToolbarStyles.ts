// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';
// [data-gd-library-toolbar] *: Steam writes a field's label and a control's caption in capitals (« RECHERCHER UN JEU »); the
//   charter never does — in the toolbar's own box only
// [data-gd-library-field] .DialogLabel: Steam's 13 px label: the charter's floor is 16
export const MANAGED_LIBRARY_CSS = `
[data-gd-library-toolbar]{display:flex;flex-direction:column;gap:14px;padding:16px;margin:10px 0 18px;border:1px solid color-mix(in srgb,currentColor 12%,transparent);border-radius:12px;background:var(--gamedeck-surface,color-mix(in srgb,var(--gd-panel) 30%,transparent));min-width:0;box-sizing:border-box}
[data-gd-library-toolbar] *{text-transform:none!important;letter-spacing:normal!important}
[data-gd-library-field] .DialogLabel{font-size:${FS_META}!important}
[data-gd-library-toolbar] [data-gd-grid]{min-width:0}
[data-gd-library-toolbar] [data-gd-grid-row]>div{min-width:0}
[data-gd-library-control]{display:flex;flex-direction:column;gap:6px;min-width:0}
[data-gd-library-control]>span{font-size:${FS_META};opacity:.7}
[data-gd-library-control]>div{min-width:0;max-width:100%;box-sizing:border-box}
[data-gd-library-toolbar] button,[data-gd-library-toolbar] [role=button],[data-gd-library-toolbar] select{position:relative!important;min-width:0!important;max-width:100%;width:100%;min-height:38px;padding:8px 12px!important;font-size:${FS_META};line-height:18px;box-sizing:border-box}
[data-gd-library-toolbar] [aria-disabled=true]{opacity:.45}
[data-gd-library-search]{display:flex;align-items:flex-end;gap:10px;min-width:0}
[data-gd-library-search]>div{flex:1;min-width:0}
[data-gd-library-toolbar] [data-gd-library-search]>button{width:auto;flex:0 0 auto}
[data-gd-library-search] .DialogInputLabelGroup{margin-bottom:0}
[data-gd-library-search] input{width:100%;min-width:0;box-sizing:border-box}
[data-gd-library-pagination]{display:flex;align-items:center;gap:10px;border-top:1px solid color-mix(in srgb,currentColor 10%,transparent);padding-top:12px;min-width:0}
[data-gd-library-pagination]>div{margin-right:auto;min-width:0;font-size:16px}
[data-gd-library-pagination]>div span{display:block;font-size:16px;opacity:.7;margin-top:3px}
[data-gd-library-toolbar] [data-gd-library-pagination]>button{width:auto;flex:0 0 auto;min-width:0!important}
@media(max-width:700px){[data-gd-library-toolbar]{padding:12px;gap:10px}[data-gd-library-pagination]{flex-wrap:wrap}[data-gd-library-pagination]>div{flex-basis:100%}}
`;
