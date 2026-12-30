/** Optional GameDeck quick-access tab. The Decky tabs hook is internal and may
 * disappear after a Steam update: failure must never block the standard Decky panel.
 * No background RPC/polling is started by this component. */
import {protectDeckyTabs} from './deckyTabsCompatibility';
import { tabsHook, useQuickAccessVisible } from '@decky/api';
import { deckyTabs } from '../ui/steamInternals';
import { useSyncExternalStore } from 'react';
import { getGameUpdateSnapshot, subscribeGameUpdates } from './gameUpdateStore';
import { ButtonItem, Focusable, NavEntryPositionPreferences, PanelSection, PanelSectionRow } from '@decky/ui';
import { FaShoppingBag } from 'react-icons/fa';
import { sanitizeFrontendError } from './frontendError';
import { openRequestedStoreEntry } from './storeNavigation';
import { tr } from './i18n';
import { cx } from '../ui/gd';
import { CxQamPanel, cxFont } from '../ui/console';

const TAB_ID = 0x47444b; // GDK: avoid native Steam tab IDs.
type TabsHook = {
  add: (tab: {id: number; title: null; content: JSX.Element; icon: JSX.Element}) => void;
  removeById: (id: number) => void;
  tabs?: any[]; render?: (...args:any[])=>any;
};
type TabStatus = { supported: boolean; registered: boolean; failures: number; reason: string };
let status: TabStatus = {supported: false, registered: false, failures: 0, reason: 'not_started'};
/** Decky's tabs hook the same way under both Deckys — @decky/api 1.2.0's `tabsHook` (Decky 4), else
 * `window.__TABS_HOOK_INSTANCE` (Decky 3.3.1) — through the shared module (ui/steamInternals). */
const hook = (): Partial<TabsHook> | null => {
  let api: unknown;
  try { api = tabsHook; } catch { api = undefined; }
  try { return (deckyTabs(api)?.hook as Partial<TabsHook>) || null; } catch { return null; }
};
export const quickAccessGameDeckStatus = (): TabStatus => ({...status});

/* Seen on a console once the quick access menu could be opened from afar: the three
 * buttons were half as wide as the panel and pushed against its right edge — a `ButtonItem` without `layout="below"`
 * keeps its left half for a label these have not — and the title and the note began under Steam's column of tabs.
 * The buttons take the whole width; the title and the note begin where the section's own content does. */
const EDGE = {padding:'0 16px'} as const;
function QuickTabPanel() {
  const visible = useQuickAccessVisible();
  // the console's quick access look (CxQamPanel), and a place named, not the plugin
  return <CxQamPanel><div data-gd-quick-tab="1" style={{width:'100%',padding:'8px 14px',boxSizing:'border-box'}}>
    <div data-gd-quick-title style={{fontSize:19,fontWeight:700,marginBottom:12,...EDGE}}>{tr('Catalogue','Catalog')}</div>
    {visible && <Focusable flow-children="column" navEntryPreferPosition={NavEntryPositionPreferences.FIRST} style={{display:'flex',flexDirection:'column',gap:8}}>
      <PanelSection title={tr('Accès rapide','Quick access')}>
        <PanelSectionRow><ButtonItem layout="below" onClick={() => openRequestedStoreEntry('catalog-discovery')}>{tr('Catalogue · Sélection','Catalog · Selection')}</ButtonItem></PanelSectionRow>
        {/* One page of every game — the Catalogue's rubric « Tous les jeux », installed first */}
        <PanelSectionRow><ButtonItem layout="below" onClick={() => openRequestedStoreEntry('catalog-alternative')}>{tr('Catalogue · Tous les jeux','Catalog · All games')}</ButtonItem></PanelSectionRow>
        <PanelSectionRow><ButtonItem layout="below" onClick={() => openRequestedStoreEntry('downloads')}>{tr('Téléchargements','Downloads')}</ButtonItem></PanelSectionRow>
      </PanelSection>
      <div data-gd-quick-note style={{fontSize:cxFont('meta'),opacity:.7,lineHeight:1.35,...EDGE}}>{tr('Le Catalogue s’ouvre aussi depuis le menu des plugins.','You can also open the Catalog from the plugins menu.')}</div>
    </Focusable>}
  </div></CxQamPanel>;
}
const updateCount = () => getGameUpdateSnapshot().items.length;
function TabIcon() {
  // Existing background update cache, no additional RPC or interval for the badge.
  const count = useSyncExternalStore(subscribeGameUpdates, updateCount);
  return <span title={count > 0 ? (count+' '+(count>1?tr('mises à jour disponibles','updates available'):tr('mise à jour disponible','update available'))) : tr('Catalogue','Catalog')} style={{display:'inline-flex',position:'relative',alignItems:'center'}}>
    <FaShoppingBag aria-label={tr('Catalogue','Catalog')} />
    {count > 0 && <span data-gd-update-badge="1" style={{position:'absolute',top:-3,right:-5,width:7,height:7,borderRadius:'50%',background:cx.warn}} />}
  </span>;
}

export function registerQuickAccessGameDeck(): {remove: () => void} | null {
  const target = hook();
  if (typeof target?.add !== 'function' || typeof target.removeById !== 'function') {
    status = {...status, supported:false, registered:false, reason:'decky_tabs_hook_unavailable'};
    return null;
  }
  status = {...status, supported:true};
  const releaseCompatibility=protectDeckyTabs(target);
  const registration={id:TAB_ID, title:null, content:<QuickTabPanel />, icon:<TabIcon />};
  try {
    target.removeById(TAB_ID); // no duplicated tab after a hot reload
    target.add(registration);
    status = {...status, registered:true, reason:'registered'};
    return {remove: () => { try {if(!Array.isArray(target.tabs)||target.tabs.includes(registration))target.removeById?.(TAB_ID);} catch {} releaseCompatibility(); status = {...status,registered:false,reason:'removed'}; }};
  } catch (error) {
    releaseCompatibility();
    status = {...status,registered:false,failures:status.failures+1,reason:'registration_failed'};
    console.warn('[GameDeck] quick access tab',sanitizeFrontendError(error));
    return null;
  }
}
