import { resumeStoreSession } from './storeSessionState';
import { useMemo } from 'react';
import { App } from '../lazyApp';
import { resetDiscoveryNavigation } from './discoveryNav';
import { resetStoreSearch } from './storeSearch';
import { useStoreEntryListener } from './useStoreEntryListener';
import { requestStoreArrivalFocus } from './storeEntryFocus';

export function FullscreenStoreSession({frontendVersion}: {frontendVersion: string}) {
  const entry = useStoreEntryListener();
  const resumedView = useMemo(() => resumeStoreSession(entry.serial, entry.view, () => {
    if (entry.view === 'catalog-discovery') {resetDiscoveryNavigation();resetStoreSearch();}
    requestStoreArrivalFocus(entry.view);   // An explicit entry lands on the rubric it opens
  }, requestStoreArrivalFocus), [entry.serial]);
  return <App key={entry.serial} fullscreen initialView="catalog-discovery" storeEntryView={resumedView} frontendVersion={frontendVersion}/>;
}
