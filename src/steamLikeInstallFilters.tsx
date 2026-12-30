import { U } from './core/sizeUnits';
import { DialogButton, Dropdown } from '@decky/ui';
import { usefulInstallFilters } from './steamLikeInstallSelection';
import { tr } from './core/i18n';

export function InstallFilters({ allSources, showFilters, setShowFilters, providers, versions, filterProvider, setFilterProvider, filterVersion, setFilterVersion, filterTransport, setFilterTransport, filterVariant, setFilterVariant, filterSize, setFilterSize, filterCoop, setFilterCoop, filterMulti, setFilterMulti, filterOnline = '*', setFilterOnline = () => {}, sortBy, setSortBy, variantRows, setMethodConfirmed, controlsOnly = false }: any) {
  if (allSources.length <= 1) return null;
  const useful = usefulInstallFilters(allSources, { provider: filterProvider, version: filterVersion, transport: filterTransport, variant: filterVariant, size: filterSize, coop: filterCoop, multi: filterMulti, online: filterOnline });
  return <div className="gd-install-filters">
    {!controlsOnly&&<DialogButton className="gd-dialog-control gd-filter-toggle" onClick={() => setShowFilters((v: boolean) => !v)}>
      {showFilters ? tr('▲ Masquer filtres / tri','▲ Hide filters / sort') : tr('▼ Filtrer / trier les éditions','▼ Filter / sort the editions')}
    </DialogButton>}
    {showFilters && <div className="gd-filter-grid">
      {useful.provider && <Dropdown rgOptions={[{ data: '*', label: tr('Toutes les sources','All sources') }, ...providers.map((x: string) => ({ data: x, label: x }))]} selectedOption={filterProvider} onChange={(o: any) => setFilterProvider(String(o?.data ?? '*'))} />}
      {useful.version && <Dropdown rgOptions={[{ data: '*', label: tr('Toutes les versions','All versions') }, ...versions.map((x: string) => ({ data: x, label: x === '__unknown__' ? tr('Version inconnue','Unknown version') : x }))]} selectedOption={filterVersion} onChange={(o: any) => setFilterVersion(String(o?.data ?? '*'))} />}
      {useful.transport && <Dropdown rgOptions={[{ data: '*', label: tr('Tous les modes','All modes') }, { data: 'torrent', label: 'Torrent' }, { data: 'direct', label: 'Direct' }, { data: 'local', label: 'Local' }]} selectedOption={filterTransport} onChange={(o: any) => { const next = String(o?.data ?? '*'); setFilterTransport(next); if (next === '*' && variantRows.length > 1) setMethodConfirmed(false); }} />}
      {useful.variant && <Dropdown rgOptions={[{data:'*',label:tr('Toutes les variantes','All variants')},{data:'standard',label:'Standard'},{data:'hypervisor',label:'Hypervisor'}]} selectedOption={filterVariant} onChange={(o:any)=>setFilterVariant(String(o?.data??'*'))}/>}
      {useful.size && <Dropdown rgOptions={[{ data: '*', label: tr('Toutes les tailles','All sizes') }, { data: 'lt10', label: `< 10 ${U[3]}` }, { data: '10-50', label: `10–50 ${U[3]}` }, { data: '50-100', label: `50–100 ${U[3]}` }, { data: 'gte100', label: `≥ 100 ${U[3]}` }, { data: 'unknown', label: tr('Taille inconnue','Unknown size') }]} selectedOption={filterSize} onChange={(o: any) => setFilterSize(String(o?.data ?? '*'))} />}
      {useful.coop && <Dropdown rgOptions={[{ data: '*', label: tr('Coop (jeu) : tous','Co-op (game): all') }, { data: 'yes', label: tr('Coop (jeu) : Oui','Co-op (game): Yes') }, { data: 'no', label: tr('Coop (jeu) : Non','Co-op (game): No') }, { data: 'unknown', label: tr('Coop (jeu) : Inconnu','Co-op (game): Unknown') }]} selectedOption={filterCoop} onChange={(o: any) => setFilterCoop(String(o?.data ?? '*'))} />}
      {useful.multi && <Dropdown rgOptions={[{ data: '*', label: tr('Multi (jeu) : tous','Multi (game): all') }, { data: 'yes', label: tr('Multi (jeu) : Oui','Multi (game): Yes') }, { data: 'no', label: tr('Multi (jeu) : Non','Multi (game): No') }, { data: 'unknown', label: tr('Multi (jeu) : Inconnu','Multi (game): Unknown') }]} selectedOption={filterMulti} onChange={(o: any) => setFilterMulti(String(o?.data ?? '*'))} />}
      {useful.online && <Dropdown rgOptions={[{ data: '*', label: tr('En ligne (version) : toutes','Online (version): all') }, { data: 'yes', label: tr('En ligne : déclaré','Online: declared') }, { data: 'no', label: tr('En ligne : non déclaré','Online: not declared') }, { data: 'unknown', label: tr('En ligne : inconnu','Online: unknown') }]} selectedOption={filterOnline} onChange={(o: any) => setFilterOnline(String(o?.data ?? '*'))} />}
      <Dropdown rgOptions={[{ data: 'recent', label: tr('Tri : plus récente','Sort: newest') }, { data: 'source', label: tr('Tri : source','Sort: source') }, { data: 'version', label: tr('Tri : version','Sort: version') }, { data: 'size', label: tr('Tri : taille','Sort: size') }, { data: 'date', label: tr('Tri : date (plus récent)','Sort: date (newest)') }, { data: 'seeders', label: tr('Tri : seeders','Sort: seeders') }]} selectedOption={sortBy} onChange={(o: any) => setSortBy(String(o?.data ?? 'recent'))} />
    </div>}
  </div>;
}
