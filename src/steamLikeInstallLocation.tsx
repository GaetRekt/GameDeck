import { DialogButton, Dropdown, Focusable } from '@decky/ui';
import { FaSyncAlt, FaHdd } from 'react-icons/fa';
import { gib } from './steamLikeMetadata';
import { linearRowButton } from './controllerLinearNav';
import { InstallFolderChoice } from './steamLikeInstallFolder';
import { tr } from './core/i18n';

export function InstallLocation({ title, updateMode, usesLibraryRoot, effectiveSrc, rows, drive, setDrive, need, recommendedNeed, storageRequested, requestStorage, storageError = '' }: any) {
  if (updateMode) return null;
  if (!usesLibraryRoot) return <div className="gd-install-choice-block"><div className="gd-section-label">{tr('Emplacement d’installation','Install location')}</div><div className="gd-install-muted">
    {String(effectiveSrc?.kind || '').toLowerCase() === 'flatpak'
      ? tr('Flatpak gère l’emplacement des données du jeu ; le Catalogue utilisera seulement son lanceur local.','Flatpak manages where the game data lives; the Catalog will only use its local launcher.')
      : tr('Cette source pointe vers un jeu déjà présent : aucun dossier de jeu ne sera déplacé.','This source points to a game already present: no game folder will be moved.')}
  </div></div>;
  const locations = rows || [], configured = locations.find((row:any) => row.selected);
  const selected = drive ? locations.find((row:any) => row.path === drive) : configured;
  // The default folder was offered twice, « Par défaut · Jeux · interne » and « Jeux · interne ·
  // recommandé ». It is offered once, as the default, with its « recommandé » kept.
  const mark = (row:any) => `${row.label || row.path}${row.recommended ? tr(' · recommandé',' · recommended') : ''}`;
  const options = [{ data:'',label:configured ? tr('Par défaut · ','Default · ')+mark(configured) : tr('Emplacement par défaut','Default location') },
    ...locations.filter((row:any) => row !== configured).map((row:any) => ({data:String(row.path || ''),label:mark(row)}))];
  const loading = storageRequested && rows === null;
  const short = !!selected && need > 0 && Number(selected.free || 0) < need;
  const marginShort = !!selected && !short && recommendedNeed > need && Number(selected.free || 0) < recommendedNeed;
  const used = selected ? Number(selected.used || (Number(selected.total || 0) - Number(selected.free || 0)) || 0) : 0;
  const progress = selected && Number(selected.total || 0) > 0 ? Math.min(100,Math.max(0,100 * used / Number(selected.total))) : 0;
  return <div className="gd-install-choice-block"><Focusable flow-children="column" data-gamedeck-nav-list className="gd-location-stable-controls" onButtonDown={linearRowButton}><div className="gd-location-heading"><div className="gd-section-label"><FaHdd aria-hidden="true"/><span>{tr('Emplacement d’installation','Install location')}</span></div>
      <DialogButton className="gd-dialog-control gd-location-card" aria-label={loading?tr('Recherche des disques…','Looking for drives…'):storageRequested?tr('Actualiser les disques','Refresh the drives'):tr('Rechercher les disques','Look for drives')} onClick={() => { if (!loading) requestStorage?.(); }} aria-busy={loading} aria-disabled={loading || undefined}>
        <span className="gd-location-icon"><FaSyncAlt/></span>
      </DialogButton>
    </div>
    <div className="gd-location-selector" role="group" aria-label={tr('Disque d’installation','Install drive')}><Dropdown rgOptions={options} selectedOption={drive && drive !== configured?.path ? drive : ''} onChange={(option:any) => setDrive(String(option?.data || ''))}/></div>
    </Focusable>
    {selected && <Focusable className="gd-location-summary" tabIndex={0} role="group" data-gd-location-summary aria-label={tr(`Emplacement : ${selected.label||selected.path} · ${gib(selected.free)} libres${need>0?` · Téléchargement : ${gib(need)}`:''}`,`Location: ${selected.label||selected.path} · ${gib(selected.free)} free${need>0?` · Download: ${gib(need)}`:''}`)} onActivate={()=>{}} onFocus={(event:any)=>{try{event.currentTarget?.scrollIntoView?.({block:'nearest',inline:'nearest'});}catch{}}}>
      <div className="gd-location-path">{selected.label||selected.path}</div>{/* The drive's name (« Jeux · interne »), never a path */}
      <div className="gd-location-storage"><span><strong>{gib(selected.free)}</strong> {tr('libres','free')}{selected.total ? tr(' sur ',' of ')+gib(selected.total) : ''}</span>{Number(selected.total)>0&&<span>{Math.round(progress)}{tr(' % utilisé','% used')}</span>}</div>
      {Number(selected.total || 0) > 0 && <div className="gd-location-bar" data-gd-location-bar data-short={short||undefined} aria-hidden="true"><span style={{width:`${progress}%`}}/></div>}{/* The charter's bar, not Steam's blue one */}
      {(short || marginShort || selected.warning) && <div className={`gd-location-warning${short ? ' gd-location-warning-hard' : ''}`}>
        {short ? tr(`Espace insuffisant : ${gib(need)} requis`,`Not enough space: ${gib(need)} required`) : marginShort ? tr(`Marge d’extraction conseillée : ~${gib(recommendedNeed)}`,`Recommended extraction margin: ~${gib(recommendedNeed)}`) : selected.warning}
      </div>}
    </Focusable>}
    {!!title && <InstallFolderChoice title={String(title)} drive={String(drive || '')}/>}
    {storageError && <div role="alert" className="gd-install-warning">{storageError}{tr(' · Relancer la détection des disques.',' · Try detecting the drives again.')}</div>}
    {!!drive && storageRequested && !loading && !selected && <div role="alert" className="gd-install-warning">{tr('Cet emplacement n’est plus disponible. Choisir un disque accessible.','This location is no longer available. Choose a reachable drive.')}</div>}
    <div className="gd-install-muted">{loading ? tr('Détection en cours…','Detecting…') : !storageRequested ? tr('Dossier par défaut vérifié avant installation.','Default folder checked before installing.') : locations.length ? tr('Choix pour cette installation.','Choice for this install.') : tr('Aucun disque détecté. Le dossier par défaut sera vérifié.','No drive found. The default folder will be checked.')}</div>
  </div>;
}
