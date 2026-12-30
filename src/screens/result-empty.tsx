import type { ScreenCtx } from '../app';
import { tr } from '../core/i18n';
export function renderResultEmpty(ctx: ScreenCtx): any {
  const { ControllerScreen, PanelSection, PanelSectionRow, fullscreen, goBack, header } = ctx;

    return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Résultat','Result'))}
        <PanelSection><PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)'}}>{tr('Ce résultat n’est plus disponible. Revenir à la recherche puis le sélectionner de nouveau.','This result is no longer available. Go back to the search and select it again.')}</div></PanelSectionRow></PanelSection>
      </ControllerScreen>
    );
  
}
