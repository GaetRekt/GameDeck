import {useEffect,useRef,useState} from 'react';
import {sanitizeFrontendError} from './frontendError';
import {tr} from './i18n';

/** A game's Proton on its page. When its own tool is an older GE-Proton, a tool no longer installed or one the Catalogue
 * does not know, the newest GE-Proton installed is proposed (backend: core/proton_choice.py) — for this game only, after a
 * confirmation; the tool it had is kept, and the same place then offers to go back to it. Nothing for a game started
 * natively or by UMU. */
export function protonChoiceWords(choice:any):{line:string;action:string;which:''|'recommended'|'back';confirm:string}{
  if(!choice?.current)return {line:'',action:'',which:'',confirm:''};
  const cur=String(choice.current),rec=String(choice.recommended||''),back=String(choice.back||'');
  if(choice.reason&&rec){
    const why=choice.reason==='missing'?tr(`${cur} n’est plus installé.`,`${cur} is no longer installed.`)
      :choice.reason==='unknown'?tr(`${cur} n’est pas un Proton que le Catalogue connaît.`,`${cur} is not a Proton the Catalog knows.`)
      :tr(`${cur} est une version plus ancienne de GE-Proton.`,`${cur} is an older GE-Proton.`);
    return {which:'recommended',action:tr(`Utiliser ${rec}`,`Use ${rec}`),
      line:tr(`Ce jeu démarre avec ${cur}. ${why} ${rec} est le Proton récent conseillé ; le retour à ${cur} reste possible ici.`,`This game starts with ${cur}. ${why} ${rec} is the advised recent Proton; going back to ${cur} stays possible here.`),
      confirm:tr(`Ce jeu démarrera avec ${rec} au lieu de ${cur}. Les autres jeux ne changent pas.`,`This game will start with ${rec} instead of ${cur}. The other games do not change.`)};
  }
  if(back)return {which:'back',action:tr(`Revenir à ${back}`,`Go back to ${back}`),
    line:tr(`Ce jeu démarre avec ${cur}. S’il marchait mieux avant, revenir à ${back}.`,`This game starts with ${cur}. If it worked better before, go back to ${back}.`),
    confirm:tr(`Ce jeu démarrera de nouveau avec ${back}.`,`This game will start with ${back} again.`)};
  return {which:'',action:'',line:tr(`Proton : ${cur}`,`Proton: ${cur}`),confirm:''};
}

export function ProtonChoice({gameId,passiveRpc,actionRpc,confirm,PanelSectionRow,ButtonItem}:any){
  const [choice,setChoice]=useState<any>(null),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  const alive=useRef(true),read=useRef(passiveRpc);read.current=passiveRpc;
  const load=()=>read.current('get_proton_choice',[gameId],15000).then((r:any)=>{if(alive.current)setChoice(r?.ok?r.choice:null);}).catch(()=>{if(alive.current)setChoice(null);});
  useEffect(()=>{alive.current=true;setChoice(null);setMessage('');void load();return()=>{alive.current=false;};},[gameId]);
  const words=protonChoiceWords(choice);
  if(!words.line)return null;
  const note={fontSize:'var(--gd-fs-meta,16px)',opacity:.75,lineHeight:1.45,overflowWrap:'break-word' as const};
  if(!words.which)return <PanelSectionRow><div data-gd-proton-choice="current" style={note}>{message||words.line}</div></PanelSectionRow>;
  const apply=async()=>{
    if(busy)return;
    if(!await confirm(tr('Changer de Proton','Change Proton'),words.confirm,words.action))return;
    setBusy(true);setMessage('');
    try{const r=await actionRpc('set_proton_choice',[gameId,words.which],tr('Proton du jeu','Game’s Proton'),30000);
      if(!alive.current)return;
      setMessage(r?.ok?tr('Réglé. Il s’applique au prochain lancement.','Set. It applies on the next launch.'):sanitizeFrontendError(r?.error||tr('Proton inchangé.','Proton unchanged.')));
      await load();
    }catch(e){if(alive.current)setMessage(sanitizeFrontendError(e));}
    finally{if(alive.current)setBusy(false);}
  };
  return <PanelSectionRow><div data-gd-proton-choice={words.which} style={{width:'100%',minWidth:0}}>
    <ButtonItem layout="below" description={message||words.line} onClick={()=>void apply()}>{busy?tr('Réglage…','Setting…'):words.action}</ButtonItem>
  </div></PanelSectionRow>;
}
