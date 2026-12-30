import {StoreFilterControl,StoreFilterStyles} from '../core/storeFilterControl';
import {providerLabel,runnerLabel} from '../core/sourceLabel';
import type { ScreenCtx } from '../app';
import { installFromPanel } from '../core/installFromPanel';
import { ManagedLibraryCard } from '../core/managedLibraryCards';
import { MANAGED_LIBRARY_CARDS_CSS } from '../core/managedLibraryCardsStyles';
import { ManagedLibraryToolbar, SORTS, STATES } from '../core/managedLibraryToolbar';
import { linearRowButton } from '../controllerLinearNav';
import { prefetchCatalogMedia, scheduleCatalogMediaPrefetch } from '../core/progressiveMedia';
import { ControllerGrid } from '../controllerGrid';
import { createLibraryReturn } from '../core/libraryReturn';
import { LocalLibraryReturnFocus } from '../core/settingsReturnFocus';
import { counted, lang, tr, said } from '../core/i18n';
import { CxMessage } from '../ui/gd';
import { CxSection } from '../ui/console';
import { ManagedGameSheet } from '../core/managedGameSheet';

const resolveImportedGameReturn = createLibraryReturn();

export function renderLibraryManager(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, DialogButton: GdButton, FaSearch, Focusable, PanelSection, PanelSectionRow, TextField, actionRpc, fullscreen, goBack, header, libCategoryFilter, libDescending, libFilter, libGrid, libPage, libProvider, libQuery, libRunner, libSort, library, libraryProviders, libraryRunners, loadManagedLibrary, managedLibrary, managedLibraryPageSize, managedLibraryTotal, managedLibraryCategories, managedLibraryBusy, msg, selectedManaged, setLibCategory, setLibCategoryFilter, setLibDescending, setLibFilter, setLibGrid, setLibNotes, setLibPage, setLibProvider, setLibQuery, setLibRunner, setLibSort, setMsg, setSelectedGame, setSelectedManaged, setView, settings, refresh } = ctx;

    const filters=['all','installed','not-installed','updates','favorites','hidden'];
    const sorters=['title','provider','version','size','updated_at','installed_at','last_played'];
    const pageSize=Number(managedLibraryPageSize|| (fullscreen?80:40));const pageCount=Math.max(1,Math.ceil(Number(managedLibraryTotal||0)/pageSize));const pageRows=managedLibrary;
    const showImports=fullscreen&&libFilter==='installed'&&libPage===0&&libProvider==='all'&&!libCategoryFilter;
    const search=String(libQuery||'').trim().toLocaleLowerCase(lang);
    const imports=showImports?library.filter((game:any)=>String(game.id||'').startsWith('local-')&&!game.catalog_id
      &&(libRunner==='all'||game.runner===libRunner)&&String(game.display_title||game.title||'').toLocaleLowerCase(lang).includes(search))
      .sort((a:any,b:any)=>String(a.display_title||a.title||'').localeCompare(String(b.display_title||b.title||''),lang,{numeric:true,sensitivity:'base'})):[];
    const importedReturn=showImports?resolveImportedGameReturn(String(ctx.lastBackView||''),imports.map((game:any)=>String(game.id))):'';
    const categoryChoices=['',...Array.from(new Set<string>((managedLibraryCategories||[]).map((x:any)=>String(x||'')).filter(Boolean)))];
    const cycleFilter=(d:number)=>{const i=filters.indexOf(libFilter);setLibPage(0);setLibFilter(filters[(i+d+filters.length)%filters.length]);};
    const turnPage=(d:number)=>setLibPage(Math.max(0,Math.min(pageCount-1,libPage+d)));
    const openManaged=(g:any)=>{ctx.focusManagedDetail?.(g.id);void prefetchCatalogMedia(g?.id,['hero','header','logo'],'detail');setSelectedManaged(g);setLibCategory(g.category||'');setLibNotes(g.prefs?.notes||'');};
    const closeManaged=()=>{ctx.returnManagedFocus?.();setSelectedManaged(null);setLibCategory('');setLibNotes('');};
    const openInstalled=async(g:any)=>{
      const id=String(g?.installed_game_id||'');
      let local=library.find((x:any)=>String(x.id)===id);
      if(!local&&id){const fresh=await actionRpc('get_game',[id],tr('Bibliothèque','Library'),10000);if(fresh?.id)local=fresh;}
      if(local){setSelectedGame(local);setView('game:'+local.id);return true;}
      await refresh();setMsg(said.warn(tr('Jeu marqué installé mais entrée locale introuvable · bibliothèque actualisée','Game marked installed but its local entry is missing · library refreshed')));return false;
    };
    const installSelected=async()=>{
      const id=String(selectedManaged?.id||'');if(!id)return;
      setMsg(tr(`Préparation de ${selectedManaged?.title||'ce jeu'}…`,`Preparing ${selectedManaged?.title||'this game'}…`));
      const fresh=await actionRpc('get_catalog_entry',[id],tr('Catalogue','Catalog'),20000);
      if(!fresh||fresh?.rpc_error||fresh?.ok===false){if(fresh?.error)setMsg(said.error(fresh.error));return;}
      if(fresh.installed){await openInstalled(fresh);return;}
      await installFromPanel({...fresh,title:fresh.title||selectedManaged.title},ctx,{done:(updated)=>{if(updated?.id)setSelectedManaged(updated);return loadManagedLibrary(libPage);}});
    };
    // The selected game opens as its own screen. Its actions used to be appended
    // under the whole result list (40–80 rows), so the controller had to travel to the
    // very bottom of the page to reach them.
    // That screen is a game's page — its picture, its title, its state, « Jouer » or « Installer » at
    // the head, then the details (core/managedGameSheet); B goes back to the game's card, nothing on the page doubles it.
    if(selectedManaged)return (
      <ControllerScreen sheet key={`managed-${selectedManaged.id}`} onBack={closeManaged} fullscreen={fullscreen}>
        <span ref={ctx.managedRootRef} hidden />
        <ManagedGameSheet ctx={ctx} game={selectedManaged} categoryChoices={categoryChoices} onInstall={installSelected} onOpenInstalled={openInstalled} onClose={fullscreen ? closeManaged : undefined}/>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
    return (
      <ControllerScreen key="managed-list" onBack={goBack} fullscreen={fullscreen} onBumper={cycleFilter} bumperHint={tr(`État : ${STATES[libFilter]||libFilter}`,`Status: ${STATES[libFilter]||libFilter}`)} onTrigger={turnPage} triggerHint={tr(`Page ${libPage+1} sur ${pageCount}`,`Page ${libPage+1} of ${pageCount}`)}>
        <span ref={ctx.managedRootRef} hidden />{header(fullscreen?tr('Tous les jeux du Catalogue','Every game in the Catalog'):tr('Jeux du Catalogue','Catalog games'))}{/* « Bibliothèque » is Steam's own library; installed games first (library_query_projection) */}
        {fullscreen?<ManagedLibraryToolbar ctx={ctx} categories={categoryChoices} pageCount={pageCount} turnPage={turnPage}/>:<PanelSection title={tr('Recherche / tri','Search / sort')}>
          <PanelSectionRow><TextField spellCheck={false} label={tr('Recherche','Search')} value={libQuery} onChange={(e:any)=>setLibQuery(e.target.value)}/></PanelSectionRow>
          <PanelSectionRow><StoreFilterStyles/><StoreFilterControl label={tr('État','Status')} value={libFilter} options={filters.map(id=>({data:id,label:STATES[id]||id}))} onChange={setLibFilter}/></PanelSectionRow>
          <PanelSectionRow><StoreFilterControl label="Source" value={libProvider} options={libraryProviders.map((id:string)=>({data:id,label:id==='all'?tr('Toutes les sources','All sources'):providerLabel(id,ctx.providers)}))} onChange={setLibProvider}/></PanelSectionRow>
          <PanelSectionRow><StoreFilterControl label={tr('Lanceur','Runner')} value={libRunner} options={libraryRunners.map((id:string)=>({data:id,label:id==='all'?tr('Tous','All'):runnerLabel(id)}))} onChange={setLibRunner}/></PanelSectionRow>
          <PanelSectionRow><StoreFilterControl label={tr('Catégorie','Category')} value={libCategoryFilter||''} defaultValue="" options={categoryChoices.map((id:string)=>({data:id,label:id||tr('Toutes','All')}))} onChange={setLibCategoryFilter}/></PanelSectionRow>
          {settings.controller_advanced_manual&&<PanelSectionRow><TextField label={tr('Catégorie manuelle (avancé)','Manual category (advanced)')} value={libCategoryFilter} onChange={(e:any)=>setLibCategoryFilter(e.target.value)}/></PanelSectionRow>}
          <PanelSectionRow><StoreFilterControl label={tr('Trier','Sort')} value={libSort} defaultValue="title" options={sorters.map(id=>({data:id,label:SORTS[id]||id}))} onChange={setLibSort}/></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" onClick={()=>setLibDescending(!libDescending)}>{tr(`Ordre : ${libDescending?'décroissant':'croissant'}`,`Order: ${libDescending?'descending':'ascending'}`)}</ButtonItem></PanelSectionRow>
          <PanelSectionRow><ButtonItem layout="below" aria-disabled={managedLibraryBusy||undefined} onClick={()=>{if(managedLibraryBusy)return;setLibPage(0);void loadManagedLibrary();}}><FaSearch/> {managedLibraryBusy?tr('Recherche…','Searching…'):tr('Appliquer','Apply')}</ButtonItem></PanelSectionRow>
          {fullscreen&&<PanelSectionRow><ButtonItem layout="below" description={tr('Jaquettes en grille (vue plein écran)','Covers in a grid (full-screen view)')} onClick={()=>setLibGrid(!libGrid)}>{tr(`Affichage : ${libGrid?'grille':'liste'}`,`View: ${libGrid?'grid':'list'}`)}</ButtonItem></PanelSectionRow>}
        </PanelSection>}
        {!!imports.length&&<LocalLibraryReturnFocus from={ctx.lastBackView}>
          <CxSection title={tr('Installations depuis un fichier','Installed from a file')}>
            {imports.map((game:any)=><PanelSectionRow key={game.id}>
              <ButtonItem layout="below" data-gd-local-return={game.id===importedReturn||undefined} onClick={()=>void openInstalled({installed_game_id:game.id})}>
                {game.display_title||game.title}
              </ButtonItem>
            </PanelSectionRow>)}
          </CxSection>
        </LocalLibraryReturnFocus>}
        {/* The charter's section, never Steam's title in capitals; full screen, the toolbar says the count */}
        <CxSection title={fullscreen?undefined:`${counted(managedLibraryTotal,'jeu','jeux','game','games')}${managedLibraryBusy?tr(' · actualisation…',' · refreshing…'):''}`}>
          {fullscreen&&<div data-gd-managed-games><style>{MANAGED_LIBRARY_CARDS_CSS}</style>
            <ControllerGrid items={pageRows} minItemWidth={150} maxColumns={libGrid?6:1} gap={12} fallbackColumns={libGrid?6:1} style={{padding:'6px 0'}} renderItem={(g:any,slot:number)=>
              <ManagedLibraryCard key={`slot-${slot}`} first={slot===0} game={g} grid={libGrid} onPrefetch={()=>scheduleCatalogMediaPrefetch(g.id,['hero','header','logo'],400)} onOpen={()=>openManaged(g)}/>}/>
            {!pageRows.length&&<div data-gd-managed-empty role="status">{managedLibraryBusy?tr('Chargement des jeux…','Loading games…'):tr('Aucun jeu ne correspond à ces filtres.','No games match these filters.')}</div>}
          </div>}
          {!fullscreen&&pageRows.map((g:any,slot:number)=><PanelSectionRow key={`slot-${slot}`}><div data-gd-managed-id={g.id}><ButtonItem layout="below" onFocus={()=>scheduleCatalogMediaPrefetch(g.id,['hero','header','logo'],400)} description={`${g.installed?tr('installé','installed'):tr('non installé','not installed')}${g.update_available?tr(' · mise à jour',' · update'):''}${g.favorite?tr(' · ★ favori',' · ★ favorite'):''}${g.category?' · '+g.category:''}`} onClick={()=>openManaged(g)}>{g.hidden?'◌ ':g.favorite?'★ ':''}{g.title}</ButtonItem></div></PanelSectionRow>)}
          {managedLibraryTotal>pageSize&&<PanelSectionRow><Focusable flow-children="row" navEntryPreferPosition={4 as any} style={{display:'flex',gap:8,width:'100%'}} onButtonDown={linearRowButton}><GdButton aria-disabled={libPage<=0||undefined} preferredFocus={libPage>0&&libPage+1>=pageCount} style={libPage<=0?{opacity:.45}:undefined} onClick={()=>turnPage(-1)}>{tr('Précédent','Previous')}</GdButton><div style={{padding:'8px',fontSize:'var(--gd-fs-meta,16px)'}}>{tr(`Page ${libPage+1} sur ${pageCount}`,`Page ${libPage+1} of ${pageCount}`)}</div><GdButton aria-disabled={libPage+1>=pageCount||undefined} preferredFocus={libPage+1<pageCount} style={libPage+1>=pageCount?{opacity:.45}:undefined} onClick={()=>turnPage(1)}>{tr('Suivant','Next')}</GdButton></Focusable></PanelSectionRow>}
        </CxSection>
        {msg && <CxMessage text={msg}/>}
      </ControllerScreen>
    );
  
}
