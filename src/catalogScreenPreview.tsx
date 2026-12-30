import { tr } from './core/i18n';
import { providerLabel } from './core/sourceLabel';
export function CatalogPreviewSection(ctx: any): any {
  const { PanelSection, PanelSectionRow, catalog } = ctx;
  return (<>
<PanelSection title={tr('Aperçu','Preview')}>
          {catalog.filter((g:any)=>!g?.stale || !!g?.installed || !!g?.adopted_shortcut).slice(0, 20).map((g: any) => (
            <PanelSectionRow key={g.id}>
              <div style={{ width: '100%' }}>
                <b>
                  {g.installed ? '✓' : '○'} {g.title}
                </b>
                <div style={{ fontSize:'var(--gd-fs-meta,13px)', opacity: 0.6 }}>
                  {g.sources?.map((s: any) => providerLabel(s.provider)).join(' · ')}
                  {g.stale ? tr(' · pas à jour',' · out of date') : ''}
                </div>
              </div>
            </PanelSectionRow>
          ))}
        </PanelSection>
  </>);
}
