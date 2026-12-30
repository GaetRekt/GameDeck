import type { ScreenCtx } from '../app';
import { Focusable } from '@decky/ui';
import { controllerReaderScroll } from '../core/controllerReaderScroll';
import { clock, recentErrors } from '../core/recentErrors';
import { tr } from '../core/i18n';

export function renderLogs(ctx: ScreenCtx): any {
  const { ControllerScreen, PanelSection, PanelSectionRow, fullscreen, goBack, header, logs } = ctx;
return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(tr('Journal','Log'))}
        <Focusable data-gd-subview-entry data-gd-store-fact="logs" tabIndex={0} role="log" aria-label={tr('Journal du Catalogue','Catalog log')} aria-live="off"
          onActivate={()=>{}} onButtonDown={controllerReaderScroll}
          style={{maxHeight:'65vh',overflowY:'auto',overscrollBehavior:'contain',padding:8,borderRadius:8}}>
        <PanelSection title={tr('Erreurs récentes','Recent errors')}>
          {(() => { const errors = recentErrors(logs, 12); return errors.length ? errors.map((x, i) => (
            <PanelSectionRow key={`e${i}`}>
              <div data-gd-recent-error={x.source} style={{ fontSize:'var(--gd-fs-meta,13px)', wordBreak: 'break-word' }}>
                {clock(x.t)} · <b>{x.source==='Appel refusé'?tr('Appel refusé','Call refused'):x.source}</b> · {x.msg.slice(0, 220)}
              </div>
            </PanelSectionRow>
          )) : <PanelSectionRow><div style={{ fontSize:'var(--gd-fs-meta,13px)', opacity: .75 }}>{tr('Aucune erreur récente.','No recent errors.')}</div></PanelSectionRow>; })()}
        </PanelSection>
        <PanelSection title={tr('Journal du service','Service log')}>
          {logs
            .slice(-30)
            .reverse()
            .map((x: any, i: number) => (
              <PanelSectionRow key={i}>
                <div style={{ fontSize:'var(--gd-fs-meta,13px)', wordBreak: 'break-word' }}>
                  {typeof x === 'string' ? x : `${x.time?.slice(11) || ''} · ${x.level === 'error' ? tr('erreur · ','error · ') : ''}${x.message}`}
                </div>
              </PanelSectionRow>
            ))}
        </PanelSection>
        </Focusable>
      </ControllerScreen>
    );
}
