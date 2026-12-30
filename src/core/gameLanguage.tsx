import {useEffect,useRef,useState} from 'react';
import {sanitizeFrontendError} from './frontendError';
import {firstControl,useFocusHandoff} from './focusHandoff';
import {tr} from './i18n';

/** Language of an installed game, when one recognised settings file of the game carries it.
 * A game without such a file gets one line saying where to change it, never a control that does nothing.
 * The choices open inline: a native menu would close the quick-access panel and lose this page. */
export function GameLanguage({gameId,passiveRpc,actionRpc,PanelSection,PanelSectionRow,ButtonItem}:any){
 const [info,setInfo]=useState<any>(null),[message,setMessage]=useState(''),[busy,setBusy]=useState(false),[open,setOpen]=useState(false);
 const alive=useRef(true),read=useRef(passiveRpc),toggle=useRef<HTMLDivElement>(null),handoff=useFocusHandoff();read.current=passiveRpc;
 const load=()=>read.current('get_game_language',[gameId],15000).then((r:any)=>{if(alive.current)setInfo(r);}).catch(()=>{if(alive.current)setInfo(null);});
 useEffect(()=>{alive.current=true;setInfo(null);setMessage('');setOpen(false);void load();return()=>{alive.current=false;};},[gameId]);
 if(!info?.ok)return null;
 const note={fontSize:'var(--gd-fs-meta,13px)',opacity:.75,lineHeight:1.45,overflowWrap:'break-word' as const};
 if(!info.supported)return <PanelSection title={tr('Langue du jeu','Game language')}><PanelSectionRow><div data-gd-game-language="unsupported" style={note}>{info.reason||tr('À régler dans les options du jeu.','Set it in the game’s options.')}</div></PanelSectionRow></PanelSection>;
 const close=()=>{handoff(()=>firstControl(toggle.current));setOpen(false);};
 const choose=async(language:string)=>{
  if(busy)return;
  if(!language||language===info.current){close();return;}
  setBusy(true);setMessage('');
  try{const result=await actionRpc('set_game_language',[gameId,language],tr('Langue du jeu','Game language'),20000);
   if(!alive.current)return;
   setMessage(result?.ok?tr(`Langue réglée sur ${result.label}. Elle s’applique au prochain lancement.${result.launcher_updated===true?' Plutonium la suit aussi.':result.launcher_updated===null?' Plutonium garde la précédente : vérifier son raccourci depuis Launchers.':''}`,`Language set to ${result.label}. It applies on the next launch.${result.launcher_updated===true?' Plutonium follows it too.':result.launcher_updated===null?' Plutonium keeps the previous one: check its shortcut in Launchers.':''}`):sanitizeFrontendError(result?.error||tr('Langue non modifiée.','Language not changed.')));
   close();await load();
  }catch(e){if(alive.current){setMessage(sanitizeFrontendError(e));close();}}
  finally{if(alive.current)setBusy(false);}
 };
 return <PanelSection title={tr('Langue du jeu','Game language')}>
  <PanelSectionRow><div ref={toggle} data-gd-game-language="supported" style={{width:'100%',minWidth:0}}>
   <ButtonItem layout="below" description={message||(info.listed_by_game?tr('Langues annoncées par le jeu.','Languages listed by the game.'):tr('Langue demandée au jeu. Un jeu qui a sa propre option de langue, ou qui ne contient pas celle-ci, peut l’ignorer : la régler alors dans ses options.','Language requested from the game. A game with its own language option, or without this language, may ignore it: set it in its options then.'))} onClick={()=>{if(!busy)setOpen(!open);}}>{busy?tr('Réglage…','Setting…'):`${info.current_label||tr('Langue non définie','Language not set')} · ${open?tr('Fermer','Close'):tr('Changer','Change')}`}</ButtonItem>
  </div></PanelSectionRow>
  {open&&(info.options||[]).map((option:any)=><PanelSectionRow key={option.id}><ButtonItem layout="below" onClick={()=>void choose(String(option.id))}>{option.id===info.current?'✓ ':''}{option.label}</ButtonItem></PanelSectionRow>)}
 </PanelSection>;
}
