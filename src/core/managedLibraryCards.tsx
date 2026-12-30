import { useManagedLibraryVisibility } from './managedLibraryVisibility';
import { Focusable } from '@decky/ui';
import { FaCheck, FaChevronRight, FaCloudDownloadAlt, FaEyeSlash, FaStar, FaSyncAlt } from 'react-icons/fa';
import { ManagedLibraryArtwork } from './managedLibraryArtwork';
import { installedOnText, tr, versionWords } from './i18n';

export function ManagedLibraryCard({game,grid,onOpen,onPrefetch,first}:{game:any;grid:boolean;onOpen:()=>void;onPrefetch:()=>void;first?:boolean}){
  const title=String(game.title||tr('Jeu sans titre','Untitled game')),gone=!!game.installed&&game.installation_state==='missing',state=gone?tr('Fichiers introuvables','Files missing'):game.installed?tr('Installé','Installed'):tr('Disponible','Available');
  const update=game.update_available?tr('Mise à jour disponible','Update available'):game.update_unknown_version?tr('Version inconnue','Unknown version'):'';
  const version=game.installed?versionWords(game.installed_version):'';   // a size or a word in its place is not a version
  const runner=({native:tr('Linux natif','Native Linux'),wine:'Wine',proton:'Proton',umu:'UMU'} as Record<string,string>)[game.runner]||'';
  const meta=[version?`Version ${version}`:game.installed&&installedOnText(game.installed_at),runner,game.category].filter(Boolean).join(' · ');
  const Status=game.installed&&!gone?FaCheck:FaCloudDownloadAlt;
  const visibility=useManagedLibraryVisibility(onPrefetch);
  return <Focusable {...visibility} autoFocus={first} data-gd-managed-id={game.id} data-gd-managed-card data-layout={grid?'grid':'list'} role="button" aria-label={[title,state,update,game.favorite?tr('Favori','Favorite'):'',game.hidden?tr('Masqué','Hidden'):''].filter(Boolean).join(' · ')}
    onActivate={onOpen} onOKButton={onOpen} focusWithinClassName="gpfocuswithin">
    <ManagedLibraryArtwork key={String(game.id)} game={game} portrait={grid}/>
    <div data-gd-managed-copy>
      <strong data-gd-managed-title title={title}>{title}</strong>
      <div data-gd-managed-badges><span data-installed={(game.installed&&!gone)||undefined}><Status aria-hidden="true"/>{state}</span>
        {update&&<span data-update><FaSyncAlt aria-hidden="true"/>{update}</span>}
        {game.favorite&&<span><FaStar aria-hidden="true"/>{tr('Favori','Favorite')}</span>}{game.hidden&&<span><FaEyeSlash aria-hidden="true"/>{tr('Masqué','Hidden')}</span>}
      </div>
      {meta&&<small data-gd-managed-meta>{meta}</small>}
    </div>
    {!grid&&<FaChevronRight data-gd-managed-open aria-hidden="true"/>}
  </Focusable>;
}
