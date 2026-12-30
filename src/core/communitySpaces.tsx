import { U, num } from './sizeUnits';
import { GdButton } from '../ui/gd';
import {useCallback,useEffect,useRef,useState} from 'react';
import {sanitizeFrontendError} from './frontendError';
import {firstControl,useFocusHandoff} from './focusHandoff';
import { tr } from './i18n';
import {confirmAction} from '../controllerModals';

const size=(bytes:unknown)=>typeof bytes==='number'&&bytes>0?(bytes>=1073741824?num(bytes/1073741824,1)+' '+U[3]:Math.max(1,Math.round(bytes/1048576))+' '+U[2]):tr('taille non mesurée','size not measured');

/** Private launcher spaces left without any association. Deleting one is always asked first, in a dialog. */
export function CommunitySpaces({launcher,passiveRpc,actionRpc,disabled,refreshKey}:any){
 const [items,setItems]=useState<any[]>([]),[message,setMessage]=useState(''),[busy,setBusy]=useState('');
 const alive=useRef(true),transport=useRef(passiveRpc),root=useRef<HTMLElement>(null),handoff=useFocusHandoff();transport.current=passiveRpc;
 const load=useCallback(async()=>{
  const reply=await transport.current('get_community_spaces',[],15000).catch(()=>null);
  if(alive.current)setItems(reply?.ok&&Array.isArray(reply.items)?reply.items.filter((row:any)=>row?.launcher===launcher&&typeof row.id==='string'):[]);
 },[launcher]);
 useEffect(()=>{alive.current=true;void load();return()=>{alive.current=false;};},[load,refreshKey]);
 const remove=async(row:any)=>{
  if(disabled||busy)return;
  // One question in a dialog (the charter's), never a second press on the same button
  const asked=row.account?tr('Il contient le client et la connexion au compte : il faudra se reconnecter.','It holds the client and the sign-in to your account: you will have to sign in again.')
   :tr('Il contient les réglages du client pour un jeu qui n’est plus associé.','It holds the client’s settings for a game that is no longer associated.');
  if(!await confirmAction(tr('Supprimer cet espace ?','Delete this space?'),asked,tr('Supprimer','Delete'))||!alive.current)return;
  setBusy(row.id);setMessage('');
  try{const result=await actionRpc('delete_community_space',[row.id],tr('Suppression de l’espace privé','Removing the private space'));
   if(!alive.current)return;
   // The pressed button disappears with its row: hand the pad focus to the next space, else to the association above, else to Back.
   if(result?.ok)handoff(()=>{const page=root.current?.closest('[data-gd-launchers]'),actions=page?.querySelectorAll('[data-gd-launcher-pair] [data-gd-launcher-actions] button');
    return firstControl(root.current?.querySelector('[data-gd-launcher-space-delete]'))||firstControl(actions?.[actions.length-1])||firstControl(page?.querySelector('[data-gd-launcher-back]'));});
   setMessage(result?.ok?tr('Espace privé supprimé.','Private space deleted.'):sanitizeFrontendError(result?.error||tr('Suppression refusée ; rien n’a été retiré.','Deletion refused; nothing was removed.')));await load();
  }catch(e){if(alive.current)setMessage(sanitizeFrontendError(e));}
  finally{if(alive.current)setBusy('');}
 };
 if(!items.length&&!message)return null;
 return <section data-gd-launcher-spaces ref={root}><h2>{tr('Espaces privés sans association','Private spaces without an association')}</h2>
  <p>{tr('Ces dossiers du client ne servent plus à aucun raccourci. Les supprimer libère de la place ; rien d’autre n’est touché.','These client folders no longer serve any shortcut. Deleting them frees space; nothing else is touched.')}</p>
  {message&&<p role="status" data-gd-launcher-notice>{message}</p>}
  {items.map((row:any)=><div data-gd-launcher-pair key={row.id}><b>{row.launcher} · {size(row.bytes)}</b>
   <div data-gd-launcher-actions><GdButton data-gd-launcher-space-delete aria-disabled={!!disabled||!!busy||undefined} onClick={()=>void remove(row)}>{busy===row.id?tr('Suppression…','Deleting…'):tr('Supprimer cet espace','Delete this space')}</GdButton></div>
  </div>)}
 </section>;
}
