import { Dropdown, Focusable, TextField } from '@decky/ui';
import { GdButton } from '../ui/gd';
import { ControllerGrid } from '../controllerGrid';
import { linearRowButton } from '../controllerLinearNav';
import { MANAGED_LIBRARY_CSS } from './managedLibraryToolbarStyles';
import { counted, tr } from './i18n';

export const STATES: Record<string,string> = {all:tr('Tous les jeux','All games'),installed:tr('Installés','Installed'),'not-installed':tr('Non installés','Not installed'),updates:tr('Mises à jour','Updates'),favorites:tr('Favoris','Favorites'),hidden:tr('Masqués','Hidden')};
export const SORTS: Record<string,string> = {title:tr('Nom du jeu','Game name'),provider:'Source',version:'Version',size:tr('Taille','Size'),updated_at:tr('Dernière modification','Last modified'),installed_at:tr('Date d’installation','Install date'),last_played:tr('Dernière partie','Last played')};
const RUNNERS: Record<string,string> = {all:tr('Toutes','All'),native:tr('Linux natif','Native Linux'),wine:'Wine',proton:'Proton',umu:'UMU'};

export function ManagedLibraryToolbar({ctx, categories, pageCount, turnPage}: {ctx:any;categories:string[];pageCount:number;turnPage:(n:number)=>void}) {
  const select = (label:string, value:string, values:string[], change:(v:string)=>void, labels:Record<string,string>={}) => (
    <div data-gd-library-control><span>{label}</span><Dropdown aria-label={label} selectedOption={value}
      rgOptions={Array.from(new Set([...values,value])).map(data=>({data,label:labels[data]||data||tr('Toutes les catégories','All categories')}))}
      onChange={(option:any)=>change(String(option.data))}/></div>
  );
  const primary = [
    select(tr('Afficher','Show'),ctx.libFilter,Object.keys(STATES),ctx.setLibFilter,STATES),
    select(tr('Trier par','Sort by'),ctx.libSort,Object.keys(SORTS),ctx.setLibSort,SORTS),
    <div data-gd-library-control><span>{tr('Ordre','Order')}</span><GdButton aria-pressed={ctx.libDescending} onClick={()=>ctx.setLibDescending(!ctx.libDescending)}>{ctx.libDescending?tr('Décroissant','Descending'):tr('Croissant','Ascending')}</GdButton></div>,
    <div data-gd-library-control><span>{tr('Affichage','View')}</span><GdButton onClick={()=>ctx.setLibGrid(!ctx.libGrid)}>{ctx.libGrid?tr('Jaquettes','Covers'):tr('Liste','List')}</GdButton></div>,
  ];
  const advanced = [
    select('Source',ctx.libProvider,ctx.libraryProviders||['all'],ctx.setLibProvider,{all:tr('Toutes les sources','All sources')}),
    select(tr('Compatibilité','Compatibility'),ctx.libRunner,ctx.libraryRunners||['all'],ctx.setLibRunner,RUNNERS),
    select(tr('Catégorie','Category'),ctx.libCategoryFilter,categories,ctx.setLibCategoryFilter),
  ];
  return <section data-gd-library-toolbar aria-label={tr('Recherche et tri','Search and sort')}>
    <style>{MANAGED_LIBRARY_CSS}</style>
    <Focusable flow-children="row" onButtonDown={linearRowButton} data-gd-library-search>
      <div data-gd-library-field><TextField spellCheck={false} label={tr('Rechercher un jeu','Search for a game')} value={ctx.libQuery} onChange={(e:any)=>ctx.setLibQuery(e.target.value)}/></div>
      <GdButton aria-disabled={ctx.managedLibraryBusy||undefined} onClick={()=>{if(!ctx.managedLibraryBusy){if(ctx.libPage===0)void ctx.loadManagedLibrary(0);else ctx.setLibPage(0);}}}>{tr('Rechercher','Search')}</GdButton>
    </Focusable>
    <ControllerGrid items={primary} minItemWidth={140} maxColumns={4} fallbackColumns={4} gap={10} renderItem={(item,i)=><div key={i}>{item}</div>}/>
    <ControllerGrid items={advanced} minItemWidth={170} maxColumns={3} fallbackColumns={3} gap={10} renderItem={(item,i)=><div key={i}>{item}</div>}/>
    {ctx.settings?.controller_advanced_manual&&<TextField label={tr('Catégorie manuelle (avancé)','Manual category (advanced)')} value={ctx.libCategoryFilter} onChange={(e:any)=>ctx.setLibCategoryFilter(e.target.value)}/>}
    {/* Entering the row (▲ from the first game) lands on the page button that can act, not on a greyed « Précédent ». */}
    <Focusable flow-children="row" onButtonDown={linearRowButton} navEntryPreferPosition={4 as any} data-gd-library-pagination>
      <div role="status" aria-live="polite"><b>{counted(Number(ctx.managedLibraryTotal||0),'jeu','jeux','game','games')}</b><span>{ctx.managedLibraryBusy?tr('Actualisation…','Refreshing…'):tr(`Page ${ctx.libPage+1} sur ${pageCount}`,`Page ${ctx.libPage+1} of ${pageCount}`)}</span></div>
      {pageCount>1&&<><GdButton aria-label={tr('Page précédente','Previous page')} aria-disabled={ctx.libPage<=0||undefined} preferredFocus={ctx.libPage>0&&ctx.libPage+1>=pageCount} onClick={()=>turnPage(-1)}>{tr('Page précédente','Previous page')}</GdButton><GdButton aria-label={tr('Page suivante','Next page')} aria-disabled={ctx.libPage+1>=pageCount||undefined} preferredFocus={ctx.libPage+1<pageCount} onClick={()=>turnPage(1)}>{tr('Page suivante','Next page')}</GdButton></>}
    </Focusable>
  </section>;
}
