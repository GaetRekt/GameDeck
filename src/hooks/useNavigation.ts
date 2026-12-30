import { useEffect, useRef, useState } from 'react';
import { consumeSettingsNavigation, registerSettingsNavigation, type SettingsNavigation } from '../core/settingsModalReturn';
import { prepareStoreNavigationFocus } from '../core/storeEntryFocus';

/** Controller-only navigation history. Kept outside App so view routing changes do not
 * collide with unrelated settings/catalog work in the main plugin component. */
export function useNavigation(initialView = 'home', storeFocus = false, rootViews: readonly string[] = [], qam = false) {
  const [resume] = useState<SettingsNavigation | null>(() => qam ? consumeSettingsNavigation() : null);
  const [view, rawSetView] = useState(resume?.view || initialView);
  const viewRef = useRef(resume?.view || initialView);
  const viewHistory = useRef<string[]>(resume?.history || []);
  const lastBackView = useRef(resume?.lastBackView || '');
  useEffect(() => qam ? registerSettingsNavigation(() => ({view:viewRef.current, history:viewHistory.current, lastBackView:lastBackView.current}), replaceView) : undefined, [qam]);

  const setView = (next: string) => {
    const current = viewRef.current;
    lastBackView.current = '';
    if (!next || next === current) return;
    if(storeFocus&&rootViews.includes(next))viewHistory.current=[];
    else viewHistory.current.push(current);
    if (viewHistory.current.length > 32) viewHistory.current.splice(0, viewHistory.current.length - 32);
    viewRef.current = next;
    if(storeFocus)prepareStoreNavigationFocus(next);
    rawSetView(next);
  };

  /** `from` keeps a Back-like focus intention (e.g. the row of a game that was just removed). */
  const replaceView = (next: string, from = '') => {
    if (!next || next === viewRef.current) return;
    lastBackView.current = from;
    if (next === 'home'||(storeFocus&&rootViews.includes(next))) viewHistory.current = [];
    else if (viewHistory.current[viewHistory.current.length - 1] === next) viewHistory.current.pop();
    viewRef.current = next;
    if(storeFocus)prepareStoreNavigationFocus(next);
    rawSetView(next);
  };

  const goBack = (onEmpty?: () => void) => {
    lastBackView.current = viewRef.current;
    const previous = viewHistory.current.pop();
    if (previous) {
      const from=viewRef.current;
      if (previous === 'home') viewHistory.current = [];
      viewRef.current = previous;
      if(storeFocus)prepareStoreNavigationFocus(previous,from);
      rawSetView(previous);
      return;
    }
    if (onEmpty) { onEmpty(); return; }
    let target = 'home';
    if (view === 'result') target = 'search';
    else if (view.startsWith('game:')) target = 'library';
    else if (view === 'source-add' || view.startsWith('source:')) target = 'sources';
    else if (view.startsWith('torrent:')) target = 'downloads';
    else if (view.startsWith('settings:') || ['storage', 'qbit', 'dependencies', 'provider-registry', 'plugin-update', 'logs'].includes(view)) target = 'settings';
    else if (['catalog', 'library-manager', 'history', 'operations', 'downloads', 'sources', 'search', 'library', 'onboarding'].includes(view)) target = 'home';
    if (target === 'home') viewHistory.current = [];
    const from=viewRef.current;   // A transfer opened without history gives its row the focus back, not the rubric
    viewRef.current = target;
    if(storeFocus)prepareStoreNavigationFocus(target,from);
    rawSetView(target);
  };

  // viewNow: the screen shown now, for an answer that comes back after the player may have left (search).
  return { view, setView, replaceView, goBack, lastBackView: lastBackView.current, viewNow: () => viewRef.current };
}
