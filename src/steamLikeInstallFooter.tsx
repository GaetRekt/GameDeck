import { DialogButton, Focusable } from '@decky/ui';
import { InstallFilters } from './steamLikeInstallFilters';

import { linearRowButton } from './controllerLinearNav';
import { FaChevronDown, FaChevronUp } from 'react-icons/fa';
import { tr } from './core/i18n';
/** No inert « Continuer » — A on a card goes on; its details are X on the card. */
export function InstallSourceFooter({showFilters,setShowFilters,finish,filterProps}:any){
  return <div className="gd-install-footer gd-install-footer-source">
    <Focusable flow-children="row" className="gd-install-footer-secondary gd-install-footer-secondary-two" onButtonDown={linearRowButton}>
      <DialogButton className="gd-dialog-control gd-filter-toggle" onClick={()=>setShowFilters((v:boolean)=>!v)}>{showFilters?<FaChevronUp aria-hidden="true"/>:<FaChevronDown aria-hidden="true"/>}<span>{showFilters?tr('Masquer filtres et tri','Hide filters and sort'):tr('Filtrer et trier','Filter and sort')}</span></DialogButton>
      <DialogButton className="gd-dialog-control" onClick={()=>finish(null)}>{tr('Annuler','Cancel')}</DialogButton>
    </Focusable>
    {showFilters&&<InstallFilters controlsOnly {...filterProps}/>} 
  </div>;
}

/** One button, the main one; its legend says what A does (« A Installer », never Steam's « Sélectionner »). « Autres versions » and the technical sheet moved into the window's folds; « Annuler »
 * doubled B (charter § 4), which closes the window. */
export function InstallConfirmFooter({onInstall,label,disabled}:any){
  return <Focusable flow-children="row" className="gd-install-footer gd-install-footer-confirm gd-install-footer-confirm-one">
    <DialogButton preferredFocus className="gd-dialog-control gd-primary-install gd-install-final" disabled={disabled} aria-disabled={disabled||undefined} onOKActionDescription={label} onClick={onInstall}>{label}</DialogButton>
  </Focusable>;
}
