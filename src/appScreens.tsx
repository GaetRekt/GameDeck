import type { ScreenCtx, ScreenRoute } from './app';
import { SettingsReturnFocus } from './core/settingsReturnFocus';
import { renderOnboarding } from './screens/onboarding';
import { renderOperations } from './screens/operations';
import { renderCatalog } from './screens/catalog';
import { CatalogAlternativeScreen } from './screens/catalog-alternative';
import { GameSourceDiscoveryScreen } from './screens/catalog-discovery';
import {CommunityLaunchersScreen} from './screens/community-launchers';
import { renderDependencies } from './screens/dependencies';
import { renderHistory } from './screens/history';
import { renderLibraryManager } from './screens/library-manager';
import { renderPluginUpdate } from './screens/plugin-update';
import { renderProviderRegistry } from './screens/provider-registry';
import { renderStorage } from './screens/storage';
import { renderSearch } from './screens/search';
import { renderResultEmpty } from './screens/result-empty';
import { renderResult } from './screens/result';
import { renderLibrary } from './screens/library';
import { renderGameDetail } from './screens/game-detail';
import { renderDownloads } from './screens/downloads';
import { renderTorrentDetail } from './screens/torrent-detail';
import { renderSources } from './screens/sources';
import { renderSourceAdd } from './screens/source-add';
import { renderSourceDetail } from './screens/source-detail';
import { renderQbit } from './screens/qbit';
import { renderSettings } from './screens/settings';
import { renderLogs } from './screens/logs';
import { renderHome } from './screens/home';

/** Which screen the panel shows for the current view. The state is built in app.tsx (`useAppScreen`). */
export function renderAppScreen({ screenCtx, selectedResult, sourceView, sourceState, sourceForm, msg, setMsg, setMsgRaw }: ScreenRoute) {
  const view = screenCtx.view;
  if (view === 'onboarding') return renderOnboarding(screenCtx);
  // legacy contract: rpc('cancel_move') is now executed through actionRpc so RPC failures are visible.
  if (view === 'operations') return renderOperations(screenCtx);
  if (view === 'catalog') return renderCatalog(screenCtx);
  if (view === 'catalog-alternative') return <CatalogAlternativeScreen {...screenCtx} />;
  if (view === 'catalog-discovery') return <GameSourceDiscoveryScreen {...screenCtx} />;
  if (view === 'community-launchers') return <CommunityLaunchersScreen {...screenCtx} />;
  if (view === 'dependencies') return renderDependencies(screenCtx);
  if (view === 'history') return renderHistory(screenCtx);
  if (view === 'library-manager') return renderLibraryManager(screenCtx);
  if (view === 'plugin-update' || view === 'plugin-update-notes') return renderPluginUpdate(screenCtx);
  if (view === 'provider-registry') return renderProviderRegistry(screenCtx);
  if (view === 'storage') return renderStorage(screenCtx);
  // The controller-first flows of search, library, sources and settings.
  if (view === 'search') return renderSearch(screenCtx);
  if (view === 'result' && !selectedResult) return renderResultEmpty(screenCtx);
  if (view === 'result' && selectedResult) return renderResult(screenCtx);
  if (view === 'library') return renderLibrary(screenCtx);
  if (view.startsWith('game:')) return renderGameDetail(screenCtx);
  if (view === 'downloads') return renderDownloads(screenCtx);
  if (view.startsWith('torrent:')) return renderTorrentDetail(screenCtx);
  if (view === 'sources') return renderSources(screenCtx);
  if (sourceView) {
    const sourceCtx:ScreenCtx={...screenCtx,msg:sourceState.message||msg,
      setMsg:(value:string)=>{sourceForm.set('message',value);setMsg(value);},
      setMsgRaw:(value:any)=>{sourceForm.set('message',value);setMsgRaw(value);}};
    return <SettingsReturnFocus key={view} view={view}>
      {view==='source-add'?renderSourceAdd(sourceCtx):renderSourceDetail(sourceCtx)}
    </SettingsReturnFocus>;
  }
  if (view === 'qbit') return renderQbit(screenCtx);
  if (view === 'settings' || view.startsWith('settings:')) return renderSettings(screenCtx);
  if (view === 'logs') return renderLogs(screenCtx);
  return renderHome(screenCtx);
}
