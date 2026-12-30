import { useEffect, useRef, useState } from 'react';
import { tr } from '../core/i18n';
import { useManagedLibraryFocus } from '../core/managedLibraryFocus';
import { loadLibraryUiState, saveLibraryUiState } from '../core/uiPersistence';

type ActionRpc = (name: string, args?: any[], label?: string, timeoutMs?: number) => Promise<any>;

/** State + paged query lifecycle for the advanced library manager.
 *
 * The previous frontend always requested at most 500 rows then paged that local
 * slice. With a 16k+ GameSourceHub catalogue, entries after the 500th were therefore impossible
 * to reach. Paging now happens in the backend: only the current 40/80-row page crosses the
 * Decky RPC bridge while the total result count remains exact.
 */
export function useManagedLibraryController(view: string, actionRpc: ActionRpc, fullscreen = false) {
  const focus = useManagedLibraryFocus();
  const persisted=useRef(loadLibraryUiState()).current;
  const [managedLibrary, setManagedLibrary] = useState<any[]>([]);
  const [managedLibraryTotal, setManagedLibraryTotal] = useState(0);
  const [managedLibraryCategories, setManagedLibraryCategories] = useState<string[]>([]);
  const [managedLibraryBusy, setManagedLibraryBusy] = useState(false);
  const requestSeq=useRef(0);
  // Change effects skip their first mount run: [view,pageSize] owns the initial restored-page load.
  // This avoids resetting the persisted page to 1 and issuing 2–3 duplicate bridge queries.
  const settled=useRef({filters:false,page:false,query:false});
  const [libQuery, setLibQuery] = useState(persisted.query);
  const [libFilter, setLibFilter] = useState(persisted.filter);
  const [libSort, setLibSort] = useState(persisted.sort);
  const [libDescending, setLibDescending] = useState(persisted.descending);
  const [libProvider, setLibProvider] = useState(persisted.provider);
  const [libRunner, setLibRunner] = useState(persisted.runner);
  const [libCategoryFilter, setLibCategoryFilter] = useState(persisted.category);
  const [selectedManaged, setSelectedManaged] = useState<any>(null);
  const [libCategory, setLibCategory] = useState('');
  const [libNotes, setLibNotes] = useState('');
  const [libPage, setLibPage] = useState(persisted.page);
  const [libGrid, setLibGrid] = useState(persisted.grid);
  const pageSize = fullscreen ? 80 : 40;
  // Entering the full-screen library arrives on the first game: once per entry, never on a
  // return from a game's detail, a page turn or a filter — those keep their own focus.
  useEffect(()=>{if(view==='library-manager'&&fullscreen)focus.arriveOnGames();},[view,fullscreen]);

  const filters: any = libFilter === 'installed' ? { installed: true }
    : libFilter === 'not-installed' ? { installed: false }
    : libFilter === 'updates' ? { updates: true }
    : libFilter === 'favorites' ? { favorite: true }
    : libFilter === 'hidden' ? { hidden: true, include_hidden: true }
    : {};
  if (libProvider !== 'all') filters.provider = libProvider;
  if (libRunner !== 'all') filters.runner = libRunner;
  if (libCategoryFilter.trim()) filters.category = libCategoryFilter.trim();

  const loadManagedLibrary = async (page = 0) => {
    const safePage=Math.max(0,Number(page||0));
    const seq=++requestSeq.current;setManagedLibraryBusy(true);
    try{
      const r = await actionRpc('query_library_page', [libQuery, filters, libSort, libDescending, safePage * pageSize, pageSize], tr('Bibliothèque','Library'), 30000);
      if(seq!==requestSeq.current||r?.rpc_error)return;
      const rows = Array.isArray(r?.items) ? r.items : [];
      const total = Math.max(0, Number(r?.total || 0));
      setManagedLibrary(rows);
      setManagedLibraryTotal(total);
      setManagedLibraryCategories(Array.isArray(r?.categories) ? r.categories.map((x:any)=>String(x||'')).filter(Boolean) : []);
      const maxPage=Math.max(0,Math.ceil(total/pageSize)-1);
      if(safePage>maxPage){setLibPage(maxPage);return;}
      if (selectedManaged) {
        const fresh = rows.find((x: any) => x.id === selectedManaged.id);
        if (fresh) {
          setSelectedManaged(fresh);
          setLibCategory(fresh.category || '');
          setLibNotes(fresh.prefs?.notes || '');
        } else {
          // The row vanished after a refresh/filter/catalog reconciliation: never leave
          // controller focus trapped on a details screen backed by stale data.
          setSelectedManaged(null);setLibCategory('');setLibNotes('');
        }
      }
    } finally { if(seq===requestSeq.current)setManagedLibraryBusy(false); }
  };

  // Entering the manager restores the last useful page instead of always jumping
  // back to page 1. Filter changes intentionally reset to page 1 because the previous
  // page number may no longer exist in the new result set.
  useEffect(() => {
    if (view !== 'library-manager') return;
    void loadManagedLibrary(libPage);
  }, [view, pageSize]);

  useEffect(() => {
    if (!settled.current.filters) { settled.current.filters = true; return; }
    if (view !== 'library-manager') return;
    if (libPage === 0) void loadManagedLibrary(0);
    else setLibPage(0);
  }, [libFilter, libSort, libDescending, libProvider, libRunner, libCategoryFilter]);

  useEffect(() => {
    if (!settled.current.page) { settled.current.page = true; return; }
    if (view !== 'library-manager') return;
    void loadManagedLibrary(libPage);
  }, [libPage]);

  // Controller keyboard/search stays responsive on 10k–20k catalogues. Keep
  // the current page visible while typing, debounce bridge traffic and ignore stale replies.
  useEffect(() => {
    if(!settled.current.query){settled.current.query=true;return;}
    if(view!=='library-manager')return;
    const id=setTimeout(()=>{if(libPage===0)void loadManagedLibrary(0);else setLibPage(0);},350);
    return()=>clearTimeout(id);
  },[libQuery]);

  useEffect(()=>{
    saveLibraryUiState({query:libQuery,filter:libFilter,sort:libSort,descending:libDescending,provider:libProvider,runner:libRunner,category:libCategoryFilter,page:libPage,grid:libGrid});
  },[libQuery,libFilter,libSort,libDescending,libProvider,libRunner,libCategoryFilter,libPage,libGrid]);

  // A choice made in a native menu reaches this component after the panel unmounted it (the menu does that): written
  // at once to what is remembered of the filters, it is read back by the next mount. The effect above never runs then.
  const through = (key: 'filter'|'sort'|'provider'|'runner'|'category', set: (value: string) => void) => (value: string) => { saveLibraryUiState({ [key]: value }); set(value); };
  return {
    ...focus, managedLibrary, setManagedLibrary, managedLibraryTotal, managedLibraryCategories, managedLibraryBusy, pageSize,
    libQuery, setLibQuery,
    libFilter, setLibFilter: through('filter', setLibFilter),
    libSort, setLibSort: through('sort', setLibSort),
    libDescending, setLibDescending,
    libProvider, setLibProvider: through('provider', setLibProvider),
    libRunner, setLibRunner: through('runner', setLibRunner),
    libCategoryFilter, setLibCategoryFilter: through('category', setLibCategoryFilter),
    selectedManaged, setSelectedManaged,
    libCategory, setLibCategory,
    libNotes, setLibNotes,
    libPage, setLibPage,
    libGrid, setLibGrid,
    loadManagedLibrary,
  };
}
