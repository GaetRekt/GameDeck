import { getGamepadNavigationTrees, Router } from '@decky/ui';
import { gameRunning } from './gameActivity';

/**
 * Whether ``doc`` is the Steam window in front of the player.
 *
 * ``document.hasFocus`` does not say that. Measured on a console: about three seconds after a
 * mouse click, and after Steam reloads its interface, no Steam window holds the browser focus any more, and
 * nothing done with a controller gives it back — only a pointer movement does. The controller goes on driving
 * the interface all the same. Every guard written with ``hasFocus`` then refused: L1/R1 no longer changed
 * section in the Store, and no focus hand-off was made (transfer « Détails », Back, dialogs).
 *
 * Steam's own navigation knows which window the controller drives: the navigation tree of that window is the
 * active one of its context. Measured: true for the main window, false while the Steam menu
 * covers it — the menu's own tree is then the active one — whatever the browser focus says.
 *
 * While a game runs, the browser focus stays the only proof that the Steam window is the one on screen.
 */
export function steamWindowInFront(doc: Document | null | undefined): boolean {
  if (!doc || sideMenuCovers(doc)) return false;
  if (typeof doc.hasFocus !== 'function') return true; // Nothing to ask: as before this helper existed.
  try { if (doc.hasFocus()) return true; } catch { return false; }
  if (doc.hidden || gameRunning()) return false;
  let trees: any[] = [];
  try { trees = getGamepadNavigationTrees() || []; } catch { return false; }
  const view = doc.defaultView;
  return !!view && trees.some((tree: any) => {
    try { return (tree?.m_window ?? tree?.Window) === view && tree.BIsActiveWithinContext?.() === true; } catch { return false; }
  });
}

/**
 * Whether one of Steam's side menus (the Steam menu, the quick access menu) is open over ``doc``.
 *
 * Measured on a console: three times the whole Steam interface froze when a side menu opened over
 * the Store while no Steam window held the browser focus (a renderer core at 100 %, memory growing by hundreds of
 * megabytes a minute). The one call stack read during a freeze was Steam's own navigation answering a storm of
 * focus losses: two windows taking the focus from each other without end. Whether GameDeck was one of the two
 * is not established; while Steam's menu store says a menu is open, nothing of GameDeck's takes the focus in the
 * window underneath, so that it cannot be. The menu's own window is never concerned.
 */
export function sideMenuCovers(doc: Document | null | undefined): boolean {
  if (!doc || /^(MainMenu|QuickAccess)/i.test(String(doc.title || ''))) return false;
  try {
    const main: any = (Router as any)?.WindowStore?.GamepadUIMainWindowInstance;
    const menus = main?.MenuStore ?? main?.m_MenuStore;
    return Number(menus?.GetOpenSideMenu?.() || 0) !== 0;
  } catch { return false; }
}
