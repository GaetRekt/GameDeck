import type { ScreenCtx } from '../app';
import { tr } from '../core/i18n';
import { providerLabel } from '../core/sourceLabel';
import { CxMessage, said } from '../ui/gd';
export function renderResult(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, Cover, PanelSection, PanelSectionRow, actionRpc, fullscreen, goBack, header, msg, refresh, selectedResult, setMsg, setSelectedResult, setView, syncSteamShortcut, variants, variantsBusy } = ctx;

    const x = selectedResult;
    return (
      <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
        {header(x.title)}
        <Cover title={x.title} url={x.artwork?.cover} />
        <PanelSection title={tr('Détails','Details')}>
          <PanelSectionRow>
            <div>
              <b>{x.version || '—'}</b>
              <br />
              <span style={{ fontSize:'var(--gd-fs-meta,13px)', opacity: 0.65 }}>{tr('Source : ','Source: ')}{providerLabel(x.provider)}</span>
            </div>
          </PanelSectionRow>
        </PanelSection>
        {variantsBusy && <PanelSection><PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.65}}>{tr('Chargement des versions…','Loading versions…')}</div></PanelSectionRow></PanelSection>}
        {variants.length > 1 && (
          <PanelSection title={tr('Versions','Versions')}>
            {variants.map((v: any) => (
              <PanelSectionRow key={v.id}>
                <ButtonItem onClick={() => setSelectedResult({ ...x, ...v })}>{v.version || v.id}</ButtonItem>
              </PanelSectionRow>
            ))}
          </PanelSection>
        )}
        <PanelSection title={tr('Installation','Install')}>
          <PanelSectionRow>
            <ButtonItem
              aria-disabled={(variantsBusy)||undefined}
              onClick={(event:any)=>{if(variantsBusy)return;return ((async () => {
                if(variantsBusy)return;
                setMsg(tr('Installation…','Installing…'));
                const r = await actionRpc('install_game', [x.provider, x.id], tr('Installation','Installing'), 1800000);
                if (r?.ok && r?.queued) {
                  setMsg(said.ok(tr('Téléchargement lancé · voir Téléchargements','Download started · open Downloads')));
                  await refresh();
                  setView('downloads');
                } else if (r?.ok) {
                  const sr = await syncSteamShortcut(r.game);
                  setMsg(sr?.ok ? said.ok(tr('Installé + Steam','Installed + Steam')) : said.ok(tr('Installé','Installed')));
                  await refresh();
                } else setMsg(said.error(r?.error || tr('Échec','Failed')));
              }) as any)(event);}}
            >
              {variantsBusy?tr('Chargement des versions…','Loading versions…'):tr('Installer','Install')}
            </ButtonItem>
          </PanelSectionRow>
        </PanelSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
  
}
