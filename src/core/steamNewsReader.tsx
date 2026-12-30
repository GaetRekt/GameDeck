import { useRef } from 'react';
import { GdButton } from '../ui/gd';
import { Focusable, ModalRoot } from '@decky/ui';
import { showModalWithFocusReturn } from './focusReturn';
import { takeVerifiedSteamFocus } from './steamFocus';
import { take } from './inputBus';
import { linearRowButton } from '../controllerLinearNav';
import { newsLanguageLabel } from '../steamCatalogContextNewsLabels';
import { formatNewsDate } from '../steamCatalogContextData';
import { tr } from './i18n';
import { gx } from './gdLook';

export function newsReaderButton(event:any,body:HTMLElement|null,actions:HTMLElement|null){
  if(!body||!event.target||!body.contains(event.target))return;
  const button=Number(event.detail?.button);
  if(button===12){const first=actions?.querySelector<HTMLElement>('button');if(!first||!takeVerifiedSteamFocus(first))return;}
  else if(button===9||button===10){
    const down=button===10;
    if((down&&body.scrollTop+body.clientHeight>=body.scrollHeight-2)||(!down&&body.scrollTop<=2))return;
    body.scrollBy({top:(down?1:-1)*Math.max(80,body.clientHeight*.7),behavior:'auto'});
  }else return;
  take(event,'steamNewsReader');
}
export function SteamNewsReader({item,language,open,closeModal,sourceOpener}:any){
  const body=useRef<HTMLDivElement|null>(null),actions=useRef<HTMLDivElement|null>(null),Root:any=ModalRoot;
  const label=newsLanguageLabel(item,language);
  const official=()=>{
    closeModal?.();
    const navigate=()=>open(item.url,sourceOpener),win=sourceOpener?.ownerDocument?.defaultView;
    if(win?.requestAnimationFrame)win.requestAnimationFrame(navigate);else navigate();
  };
  return <Root closeModal={closeModal} onCancel={closeModal}>
    <Focusable data-gd-news-reader flow-children="column" style={{width:'100%',maxWidth:820,minWidth:0,boxSizing:'border-box',maxHeight:'80vh',display:'flex',flexDirection:'column',gap:14,padding:6}}>
      <style>{`[data-gd-news-body].gpfocus{box-shadow:${gx.ringArt};outline:none}`}</style>
      <header><small style={{opacity:.65}}>{tr('Annonces Steam ·','Steam news ·')} {formatNewsDate(Number(item.date||0),language)}</small>
        <h2 style={{fontSize:24,lineHeight:1.2,margin:'8px 0'}}>{item.title}</h2>{label&&<p style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.7}}>{label}</p>}
      </header>
      <small style={{opacity:.65}}>{tr('↑↓ Lire · → Actions · B Retour','↑↓ Read · → Actions · B Back')}</small>
      <Focusable ref={body} data-gd-news-body autoFocus preferredFocus tabIndex={0} role="group" aria-label={tr("Lire l’annonce","Read the announcement")}
        onActivate={()=>{}} onButtonDown={(e:any)=>newsReaderButton(e,body.current,actions.current)}
        style={{overflowY:'auto',minWidth:0,overflowWrap:'break-word',minHeight:100,maxHeight:'52vh',padding:'10px 16px',borderRadius:8,border:'1px solid currentColor',lineHeight:1.65,fontSize:16,whiteSpace:'pre-wrap'}}>
        {item.article||item.blurb||tr('Le texte de cette annonce est disponible sur Steam.','The text of this announcement is available on Steam.')}
      </Focusable>
      {item.article_truncated&&<small>{tr('Extrait limité ; la page Steam contient le texte complet.','Limited excerpt; the Steam page has the full text.')}</small>}
      <Focusable ref={actions} data-gamedeck-linear-actions="1" flow-children="row" onButtonDown={linearRowButton} style={{display:'flex',gap:12}}>
        <GdButton style={{flex:'1 1 0',width:'auto',minWidth:0,whiteSpace:'normal'}} onClick={closeModal}>{tr('Retour à la fiche','Back to the game page')}</GdButton>
        <GdButton style={{flex:'1 1 0',width:'auto',minWidth:0,whiteSpace:'normal'}} onClick={official}>{tr('Ouvrir la page Steam ↗','Open the Steam page ↗')}</GdButton>
      </Focusable>
    </Focusable>
  </Root>;
}
export function openSteamNewsReader(item:any,language:string,open:(url:string,hint?:Element|null)=>void,hint?:Element|null){
  return showModalWithFocusReturn(<SteamNewsReader item={item} language={language} open={open} sourceOpener={hint}/>,hint);
}
