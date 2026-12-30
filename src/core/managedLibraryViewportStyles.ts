/** Only the Library owns this viewport; never scroll Steam's footer with its games. */
export const MANAGED_LIBRARY_VIEWPORT_CSS=`
[data-gd-store-layout][data-gd-library-layout]{height:100vh;min-height:0;grid-template-rows:minmax(0,1fr);overflow:hidden;padding-bottom:max(64px,calc(var(--gamepadui-current-footer-height,40px) + 20px))}
[data-gd-library-layout]>[data-gd-store-sidebar]{height:100%;min-height:0}
[data-gd-library-layout]>[data-gd-store-main]{height:100%;min-height:0;display:flex;flex-direction:column;overflow:hidden}
[data-gd-library-layout] [data-gd-store-search]{flex-shrink:0;width:100%;align-self:flex-start}
[data-gd-library-layout] [data-gd-store-page]{flex:1;min-height:0;overflow-y:auto;overflow-x:hidden;overscroll-behavior:contain;padding:0 4px 12px;box-sizing:border-box;scrollbar-width:none}
[data-gd-library-layout] [data-gd-store-page]::-webkit-scrollbar{display:none}
@media(max-height:600px){[data-gd-library-layout] [data-gd-managed-art][data-portrait]{height:64px}}
`;
