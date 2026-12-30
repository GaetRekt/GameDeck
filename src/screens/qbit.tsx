import type { ScreenCtx } from '../app';
import { renderQbitManagedPanel } from '../qbitManagedPanel';
import { renderQbitConnectionPanel } from '../qbitConnectionPanel';
import { DebridPanel } from '../debridPanel';
import { tr } from '../core/i18n';
import { CxMessage } from '../ui/gd';

export function renderQbit(ctx: ScreenCtx): any {
  const { ControllerScreen, backendBanner, fullscreen, goBack, header, msg } = ctx;
  return (
    <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
      {header(tr('Téléchargements torrent','Torrent downloads'))}
      {backendBanner}
      {renderQbitManagedPanel(ctx)}
      {renderQbitConnectionPanel(ctx)}
      <DebridPanel ctx={ctx} />
      {msg && <CxMessage text={msg}/>}
    </ControllerScreen>
  );
}
