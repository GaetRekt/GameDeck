import {useEffect,useRef,useState} from 'react';
import {DialogHeader,Focusable,ModalRoot} from '@decky/ui'; import {GdButton} from '../ui/gd';   // the console's one button
import {FaGamepad,FaSkull,FaSyncAlt,FaUser,FaUsers} from 'react-icons/fa';
import {LAUNCH_MODE_CSS} from './launchModeStyles';
import {lookAtDialogFocus} from './launchModeFocus';import {preferredMode,rememberMode} from './launchModeMemory';
import {LaunchServersEntry} from './launchServers';
import { tr } from './i18n';

type Prompt={game_id:string;title:string;modes:{id:string;label:string}[]};
type Reply={ok:boolean;error?:string;cancelled?:boolean};
type Props={prompt:Prompt;onChoose:(mode:string|null)=>Promise<Reply>;closeModal?:()=>void};
const failures:Record<string,string>={
 launch_request_expired:tr('Cette demande a expiré. Annuler puis relancer le jeu.','This request expired. Cancel, then launch the game again.'),
 mode_target_changed:tr('Les fichiers du jeu ont changé. Annuler puis vérifier l’installation.','The game’s files changed. Cancel, then check the install.'),
 mode_target_unavailable:tr('Un mode du jeu est indisponible. Annuler puis vérifier l’installation.','A game mode is unavailable. Cancel, then check the install.'),
 installation_changed:tr('L’installation a changé. Annuler puis rouvrir sa fiche.','The install changed. Cancel, then reopen its page.'),
};

/** Owned by the permanent frontend, not by a QAM App that Steam may unmount. */
export function LaunchModeDialog({prompt,onChoose,closeModal}:Props){
 const mounted=useRef(true),state=useRef({busy:'',cancelling:false,settled:false});
 const [busy,setBusy]=useState(''),[error,setError]=useState('');useEffect(()=>()=>{mounted.current=false;state.current.settled=true;},[]);
 const box=useRef<HTMLDivElement|null>(null),preferred=useRef(preferredMode(prompt.game_id,prompt.modes)).current;   // the mode chosen last for this game, else the first
 useEffect(()=>lookAtDialogFocus(()=>box.current,()=>mounted.current),[]);
 useEffect(()=>{try{window.dispatchEvent(new CustomEvent('consoledeck:question',{detail:{title:prompt.title}}));}catch{}},[]);   // ConsoleDeck's launch curtain goes, the question is seen at once (CoD2 · CB Launcher)
 const choose=async(mode:string|null)=>{
  const s=state.current;
  if(s.settled||!mounted.current||(mode===null?s.cancelling:s.busy||s.cancelling))return;
  if(mode===null)s.cancelling=true;else s.busy=mode;
  setBusy(mode===null?'cancel':mode);setError('');
  try{
   const reply=await onChoose(mode);
   if(!mounted.current||s.settled)return;
   if(reply?.ok||(mode===null&&reply?.error==='launch_request_expired')){s.settled=true;if(mode!==null)rememberMode(prompt.game_id,mode);closeModal?.();return;}
   if(mode!==null&&s.cancelling)return;
   setError(failures[reply?.error||'']||tr('Impossible de confirmer le mode. Réessayer ou annuler.','Could not confirm the mode. Try again or cancel.'));
  }catch{if(mounted.current&&!s.settled&&!(mode!==null&&s.cancelling))setError(tr('Le Catalogue ne répond pas. Réessayer ou annuler.','The Catalog is not answering. Try again or cancel.'));}
  finally{if(mode===null)s.cancelling=false;else if(s.busy===mode)s.busy='';if(mounted.current&&!s.settled)setBusy(s.cancelling?'cancel':s.busy);}
 };
 return <ModalRoot modalClassName="gd-launch-mode-modal" closeModal={()=>void choose(null)} onCancel={()=>void choose(null)} onEscKeypress={()=>void choose(null)} bDisableBackgroundDismiss>
  <style>{LAUNCH_MODE_CSS}</style>
  <div ref={box} className="gd-launch-mode-dialog" data-gd-launch-modes={prompt.game_id}>
   <DialogHeader>{prompt.title}</DialogHeader>
   <p>{tr('Choisir un mode pour ce lancement.','Choose a mode for this launch.')}</p>
   <Focusable className="gd-launch-mode-choices">{prompt.modes.map((mode,i)=>{
    const Icon=mode.id==='solo'?FaUser:mode.id==='multiplayer'?FaUsers:mode.id==='zombies'?FaSkull:mode.id==='connect'?FaSyncAlt:FaGamepad;
    return <GdButton key={mode.id} className="gd-launch-mode-choice" preferredFocus={i===preferred} data-gd-preferred={i===preferred||undefined}
     aria-disabled={!!busy||undefined} onClick={()=>void choose(mode.id)}><Icon aria-hidden="true"/><strong>{busy===mode.id?tr('Lancement…','Launching…'):mode.label}</strong></GdButton>;
   })}</Focusable>
   <LaunchServersEntry pair={prompt.game_id} busy={!!busy} leave={async()=>{await choose(null);return state.current.settled;}}/>
   {error&&<p role="alert">{error}</p>}
   <GdButton className="gd-launch-mode-cancel" aria-disabled={state.current.cancelling||undefined} onClick={()=>void choose(null)}>{busy==='cancel'?tr('Annulation…','Cancelling…'):tr('Annuler','Cancel')}</GdButton>
  </div>
 </ModalRoot>;
}
