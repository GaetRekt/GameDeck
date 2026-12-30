import type { ScreenCtx } from '../app';
import { installFromPanel } from '../core/installFromPanel';
import { prefetchCatalogMedia, scheduleCatalogMediaPrefetch } from '../core/progressiveMedia';
import { tr, said } from '../core/i18n';
import { providerLabel } from '../core/sourceLabel';

function normalized(value:any){return String(value||'').trim().toLocaleLowerCase();}
// A word like « metal » brought 193 rows of sources into the panel: a column nobody scrolls.
const SOURCE_ROWS=30;
// A catalogue sheet still loading opened after the player had left the search (Steam's sheet
// over the home screen). Each choice takes a number; an answer acts only if it is still the latest choice and the player
// is still on the screen where it was made.
let catalogOpening=0;

export function renderSearch(ctx: ScreenCtx): any {
  const { ButtonItem, ControllerScreen, FaSearch, Navigation, PanelSection, PanelSectionRow, TextField, actionRpc, fullscreen, goBack, header, library, q, refresh, results, searchBusy, setMsg, setQ, setResults, setSearchBusy, setSelectedGame, setSelectedResult, setVariants, setVariantsBusy, setView, variantsRequest, viewNow } = ctx;
  const locals=results.filter((x:any)=>x.result_kind==='library');
  const catalogRows=results.filter((x:any)=>x.result_kind==='catalog');
  const sourceRows=results.filter((x:any)=>!x.result_kind||x.result_kind==='source');

  const openProviderResult=async(x:any)=>{
    const req=++variantsRequest.current;
    setSelectedResult(x);setVariants([]);setVariantsBusy(true);setView('result');
    try {
      const r = await actionRpc('get_variants', [x.provider, x.id], tr('Variantes','Variants'), 30000);
      if(req===variantsRequest.current && !r?.rpc_error)setVariants(Array.isArray(r) ? r : []);
    } finally { if(req===variantsRequest.current)setVariantsBusy(false); }
  };
  const openCatalogResult=async(x:any)=>{
    const ticket=++catalogOpening,from=viewNow?.();
    const left=()=>ticket!==catalogOpening||(!!viewNow&&viewNow()!==from);
    void prefetchCatalogMedia(x.id,['hero','header','logo'],'detail');
    setMsg(tr(`Ouverture de ${x.title}…`,`Opening ${x.title}…`));
    const fresh=await actionRpc('get_catalog_entry',[x.id],tr('Catalogue','Catalog'),20000);
    if(left())return;
    if(!fresh||fresh?.rpc_error||fresh?.ok===false){if(fresh?.error)setMsg(said.error(fresh.error));return;}
    if(fresh.installed&&fresh.installed_game_id){
      let local=library.find((g:any)=>g.id===fresh.installed_game_id);
      if(!local){const row=await actionRpc('get_game',[String(fresh.installed_game_id)],tr('Bibliothèque','Library'),10000);if(row?.id)local=row;}
      if(left())return;
      if(local){setSelectedGame(local);setView('game:'+local.id);return;}
      await refresh();setMsg(said.warn(tr('Jeu marqué installé mais entrée locale introuvable · bibliothèque actualisée','Game marked installed but its local entry is missing · library refreshed')));return;
    }
    // A store_appid may exist for a game that is not owned/registered in Steam; only an
    // actual Steam-library app id is safe to route to /library/app. Keep store_appid only
    // as metadata for the GameDeck install dialog.
    const libraryAppId=Number(fresh.steam_appid||0);
    if(libraryAppId>0){
      try{Navigation.Navigate(`/library/app/${libraryAppId>>>0}`);(Navigation as any).CloseSideMenus?.();setMsg('');return;}
      catch{/* non-Steam entries continue with the GameDeck dialog */}
    }
    await installFromPanel({...fresh,title:fresh.title||x.title},ctx,{left});
  };

  const runSearch=async()=>{
    const query=q.trim();
    if(!query){setResults([]);setMsg(said.warn(tr('Saisir un nom de jeu','Type a game name')));return;}
    if(searchBusy)return;
    setSearchBusy(true);
    try {
      const needle=normalized(query);
      // Twelve installed games at most; the walk stops at a thirteenth, which only says « there are more ».
      const localMatches:any[]=[];let localMore=false;
      for(const g of (library||[])){if(!normalized(g?.title).includes(needle))continue;if(localMatches.length===12){localMore=true;break;}
        localMatches.push({result_kind:'library',id:g.id,title:g.title,game:g,provider:tr('Bibliothèque','Library'),version:g.version,artwork:g.artwork});}
      if(localMore)localMatches.forEach(x=>{x.library_more=true;});
      const localGameIds=new Set(localMatches.map((x:any)=>String(x?.game?.id||x?.id||'')));
      const localCatalogIds=new Set(localMatches.map((x:any)=>String(x?.game?.catalog_id||'')).filter(Boolean));
      // Each part is shown when it arrives: the installed games at once, the catalogue in a second, the sources —
      // up to forty-five seconds — last. Nothing was shown before all three had answered.
      // A part that failed is named: « Aucun résultat » only when every part answered and found nothing.
      let catalog:any[]=[],providers:any[]=[],waiting=2;const failed:string[]=[];
      const broken=(r:any,part:string)=>{if(!Array.isArray(r)&&(r?.rpc_error||r?.ok===false))failed.push(part);};
      const show=()=>{const combined=[...localMatches,...catalog,...providers];setResults(combined);const named=['Catalogue','Sources'].filter(x=>failed.includes(x)),shown=named.map(x=>x==='Catalogue'?tr('Catalogue','Catalog'):x);setMsg(waiting?tr('Recherche dans le catalogue et les sources…','Searching the catalog and the sources…'):named.length?said.warn(tr(`${shown.join(' et ')} indisponible${named.length>1?'s':''} · relancer la recherche`+(combined.length?' · résultats partiels':''),`${shown.join(' and ')} unavailable · search again`+(combined.length?' · partial results':''))):combined.length?'':tr('Aucun résultat','No results'));};
      show();
      await Promise.all([
        actionRpc('search',[query],tr('Recherche des sources','Searching the sources'),45000).then((providerResult:any)=>{
          broken(providerResult,'Sources');const seenR=new Set<string>();
          providers=(Array.isArray(providerResult)?providerResult:[]).filter((x:any,i:number)=>{
            const provider=String(x?.provider||''),id=String(x?.id||'');
            const k=provider&&id?`${provider}:${id}`:`fallback:${i}:${String(x?.title||'')}:${String(x?.version||'')}`;
            if(seenR.has(k))return false;seenR.add(k);return true;
          }).map((x:any)=>({...x,result_kind:'source'}));
        }).catch(()=>{failed.push('Sources');}).finally(()=>{waiting--;show();}),   // a part that fails leaves the others shown
        actionRpc('search_catalog',[query,20],tr('Recherche dans le catalogue','Searching the catalog'),20000).then((catalogResult:any)=>{
          broken(catalogResult,'Catalogue');const catalogSeen=new Set<string>();
          catalog=(Array.isArray(catalogResult)?catalogResult:[]).filter((x:any)=>(ctx as any).settings?.catalog_show_adult===true||x?.adult!==true).filter((x:any)=>{   // Adult content hidden unless shown
            const id=String(x?.id||'');if(!id||catalogSeen.has(id))return false;catalogSeen.add(id);
            // An installed managed game already has a richer local result above; do not
            // show the same title twice in the unified search just because it also lives
            // in catalog.json. Raw provider hits stay in their own section on purpose.
            if(x?.installed&&(localCatalogIds.has(id)||localGameIds.has(String(x?.installed_game_id||''))))return false;
            return true;
          }).map((x:any)=>({...x,result_kind:'catalog',provider:tr('Catalogue','Catalog')}));
        }).catch(()=>{failed.push('Catalogue');}).finally(()=>{waiting--;show();}),   // a part that fails leaves the others shown
      ]);
    } finally {setSearchBusy(false);}
  };

  const resultRow=(x:any,kind:'library'|'catalog'|'source')=>{const mediaId=kind==='catalog'?x.id:kind==='library'?x.game?.catalog_id:'';const cover=String(x?.artwork?.cover||x?.game?.artwork?.cover||'');return <PanelSectionRow key={`${kind}:${x.provider||''}:${x.id}`}>
    <ButtonItem layout="below"
      onFocus={()=>mediaId&&scheduleCatalogMediaPrefetch(mediaId,['hero','header','logo'],400)}
      description={kind==='library'?tr('Installé · ouvrir la fiche locale','Installed · open the local page'):kind==='catalog'?tr(`${x.installed?'Installé · ':''}${Number(x.source_count||x.sources?.length||0)} ${(Number(x.source_count||x.sources?.length||0))>1?'sources':'source'} · ${Number(x.score||0)>0?`correspondance ${Math.round(Number(x.score)*100)} %`:'fiche unifiée'}`,`${x.installed?'Installed · ':''}${Number(x.source_count||x.sources?.length||0)} ${(Number(x.source_count||x.sources?.length||0))>1?'sources':'source'} · ${Number(x.score||0)>0?`${Math.round(Number(x.score)*100)}% match`:'merged page'}`):`${providerLabel(x.provider)}${x.version?' · '+x.version:''}`}
      onClick={()=>{if(kind!=='catalog')catalogOpening++;if(mediaId)void prefetchCatalogMedia(mediaId,['hero','header','logo'],'detail');return kind==='library'?(setSelectedGame(x.game),setView('game:'+x.id)):kind==='catalog'?void openCatalogResult(x):void openProviderResult(x);}}>
      <span style={{display:'flex',alignItems:'center',gap:10,minWidth:0}}>{cover&&<img src={cover} alt="" loading="lazy" decoding="async" style={{width:42,height:58,objectFit:'cover',borderRadius:4,flex:'0 0 auto'}}/>}<span style={{overflow:'hidden',textOverflow:'ellipsis'}}>{x.title}</span></span>
    </ButtonItem>
  </PanelSectionRow>};

  return (
    <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
      {header(tr('Recherche','Search'))}
      <PanelSection>
        <PanelSectionRow><TextField spellCheck={false} label={tr('Nom du jeu','Game name')} value={q} onChange={(e:any)=>setQ(e.target.value)} /></PanelSectionRow>
        <PanelSectionRow><ButtonItem layout="below" aria-disabled={(searchBusy)||undefined} onClick={()=>void runSearch()}><FaSearch /> {searchBusy?tr('Recherche…','Searching…'):tr('Rechercher partout','Search everywhere')}</ButtonItem></PanelSectionRow>
      </PanelSection>
      {!!locals.length&&<PanelSection title={tr(`Bibliothèque · ${locals.length}${locals.some((x:any)=>x.library_more)?' premiers':''}`,`Library · ${locals.some((x:any)=>x.library_more)?'first ':''}${locals.length}`)}>{locals.map((x:any)=>resultRow(x,'library'))}
        {locals.some((x:any)=>x.library_more)&&<PanelSectionRow><div role="note" style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.75,lineHeight:1.45}}>{tr('D’autres jeux installés correspondent : préciser la recherche pour les voir.','More installed games match: narrow the search to see them.')}</div></PanelSectionRow>}</PanelSection>}
      {!!catalogRows.length&&<PanelSection title={tr(`Catalogue · ${catalogRows.length}`,`Catalog · ${catalogRows.length}`)}>{catalogRows.map((x:any)=>resultRow(x,'catalog'))}</PanelSection>}
      {!!sourceRows.length&&<PanelSection title={`Sources · ${sourceRows.length}`}>{sourceRows.slice(0,SOURCE_ROWS).map((x:any)=>resultRow(x,'source'))}
        {sourceRows.length>SOURCE_ROWS&&<PanelSectionRow><div role="note" style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.75,lineHeight:1.45}}>{tr(`${sourceRows.length-SOURCE_ROWS} ${sourceRows.length-SOURCE_ROWS>1?'autres résultats':'autre résultat'} des sources : préciser la recherche pour les voir.`,`${sourceRows.length-SOURCE_ROWS} more ${sourceRows.length-SOURCE_ROWS>1?'results':'result'} from the sources: narrow the search to see them.`)}</div></PanelSectionRow>}</PanelSection>}
      {!results.length&&!searchBusy&&<PanelSection title={tr('Résultats','Results')}><PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta,13px)',opacity:.65}}>{tr('Recherche simultanée : jeux installés, Catalogue et sources configurées.','Searches at once: installed games, the Catalog and the configured sources.')}</div></PanelSectionRow></PanelSection>}
    </ControllerScreen>
  );
}
