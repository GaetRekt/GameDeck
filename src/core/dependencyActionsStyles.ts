/** Keep native Steam controls inside their own QAM/fullscreen action row. */
export const DEPENDENCY_ACTIONS_CSS = `
.gd-dependency-row{padding-bottom:12px}
.gd-dependency-actions{display:flex;gap:12px;margin-top:6px;min-width:0;width:100%;align-items:stretch}
.gd-dependency-actions>button.gd-dependency-action{
  min-width:0!important;max-width:100%;width:auto!important;flex:1 1 0!important;
  height:auto!important;white-space:normal!important;overflow-wrap:break-word;box-sizing:border-box;
}
`;
