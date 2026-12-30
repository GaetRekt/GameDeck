import { Focusable } from '@decky/ui';
import { ControllerGrid } from './controllerGrid';
import { tr } from './core/i18n';

/** Real controller stops let long facts scroll into view without moving the footer. */
export function InstallTechnicalFacts({ rows, full = false }: { rows: Array<[string,string]>; full?: boolean }) {
  return <div className={full ? 'gd-install-details-full-grid' : 'gd-install-details-grid'}>
    <ControllerGrid items={rows} minItemWidth={230} maxColumns={2} fallbackColumns={2} gap={8}
      renderItem={([label,value]) => <Focusable key={label} tabIndex={0} role="group" aria-label={`${label}${tr(' : ',': ')}${value}`}
        data-gd-technical-fact={label} className="gd-install-detail-cell" onActivate={()=>{}}
        onFocus={(event:any)=>{try{event.currentTarget?.scrollIntoView?.({block:'nearest',inline:'nearest'});}catch{}}}>
        <div className="gd-release-fact-label">{label}</div><div className="gd-release-fact-value">{value}</div>
      </Focusable>} />
  </div>;
}
