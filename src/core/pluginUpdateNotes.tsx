import {Focusable} from '@decky/ui';
import { GdButton } from '../ui/gd';
import {controllerReaderScroll} from './controllerReaderScroll';
import {tr} from './i18n';
import { gx } from './gdLook';

/** Plain release text stays out of the initial update/action viewport. */
export function PluginUpdateNotes({notes,version,closeModal}:any){
 const text=String(notes||''),limit=16000;
 return <Focusable flow-children="column" data-gd-update-notes-reader style={{width:'min(820px,calc(100vw - 48px))',maxWidth:'100%',maxHeight:'82vh',minWidth:0,boxSizing:'border-box',display:'flex',flexDirection:'column',gap:12,padding:8}}>
   <style>{`[data-gd-update-notes-body].gpfocus{box-shadow:var(--cx-ring,0 0 0 3px ${gx.ink},0 0 0 5px currentColor);outline:none}`}</style>
   <h2 data-gd-about style={{margin:0,fontSize:22,lineHeight:1.2,overflowWrap:'break-word'}}>GameDeck {version}{tr(' · Informations de version',' · Version information')}</h2>
   <small>{tr('↑↓ Lire · B Retour','↑↓ Read · B Back')}</small>
   <Focusable data-gd-update-notes-body autoFocus preferredFocus tabIndex={0} role="group" aria-label={tr('Lire les notes de version','Read the version notes')} onActivate={()=>{}} onButtonDown={controllerReaderScroll}
    style={{overflowY:'auto',minHeight:80,maxHeight:'52vh',minWidth:0,whiteSpace:'pre-wrap',overflowWrap:'break-word',fontSize:16,lineHeight:1.6,padding:'10px 14px',border:'1px solid currentColor',borderRadius:8}}>{text.slice(0,limit)}</Focusable>
   {text.length>limit&&<small>{tr(`Notes limitées à ${limit} caractères ; texte intégral dans la version.`,`Notes cut at ${limit} characters; see the version for the full text.`)}</small>}
   <GdButton onClick={closeModal} style={{width:'100%',minWidth:0,whiteSpace:'normal'}}>{tr('Retour à la mise à jour','Back to the update')}</GdButton>
  </Focusable>
;
}

/** Keep the reader in the same QAM App: a Steam modal unmounts that App and
 * loses its view history. No global modal, route or focus takeover is needed. */
export function renderPluginUpdateNotes(ctx:any){
 const {ControllerScreen,fullscreen,goBack,header,pluginUpdate}=ctx,u=pluginUpdate||{},latest=u.latest;
 const summary=tr(`Installée : ${u.current||'—'}\nDernière publiée : ${latest?.version||'à vérifier'}`,`Installed: ${u.current||'—'}\nLatest published: ${latest?.version||'to check'}`);
 const text=summary+'\n\n'+(latest?.notes?tr(`Notes de ${latest.version}\n${latest.notes}`,`Notes for ${latest.version}\n${latest.notes}`):tr('Aucune note de publication disponible.','No version notes available.'));
 return <ControllerScreen onBack={goBack} fullscreen={fullscreen}>
  {header(tr('Informations de version','Version information'))}
  <PluginUpdateNotes notes={text} version={u.current} closeModal={goBack}/>
 </ControllerScreen>;
}
