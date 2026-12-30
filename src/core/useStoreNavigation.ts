import { useNavigation } from '../hooks/useNavigation';
import { STORE_TABS } from './storeNavigation';
import { storeView } from './storeViewPolicy';

export function useStoreNavigation(initialView: string, storeMode: boolean, qam = false) {
  const navigation = useNavigation(storeMode ? storeView(initialView) : initialView, storeMode, STORE_TABS.map(tab => tab.view), qam);
  return {...navigation,
    setView: (next: string) => navigation.setView(storeMode ? storeView(next) : next),
    replaceView: (next: string, from = '') => navigation.replaceView(storeMode ? storeView(next) : next, from),
  };
}
