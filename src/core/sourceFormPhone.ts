import { openPairing } from '../controllerPairing';
import { remoteSourceTypes, sourceLabel } from './runtime';
import type { SourceFormSession } from './sourceFormSession';
import { tr, said } from './i18n';

/** Results belong to the form session, not to the QAM component Steam may unmount.
 * Existing-source edits only fill the form; only the explicit add flow persists. */
export async function receiveSourceFromPhone(form:SourceFormSession, saveNow:boolean, ops:{
  actionRpc:(name:string,args:any[],label:string,timeout?:number)=>Promise<any>;
  refresh:()=>Promise<any>; setMsg:(value:string)=>void;
}) {
  const token=form.token(), initial=form.get();
  const message=(value:string)=>{form.set('message',value);ops.setMsg(value);};
  const r=await openPairing('source_url',tr('Adresse de la source','Source address'));
  if(!form.current(token))return;
  const f=r?.ok?r.fill:null;
  if(!f?.url)return;
  const accepted=['auto','manifest','hydra','gitea','github'];
  const type=accepted.includes(String(f.type||''))?String(f.type):(remoteSourceTypes.includes(initial.srcType)?initial.srcType:'auto');
  const name=String(f.name||initial.srcName||sourceLabel[type]||'Source').trim().slice(0,80);
  form.set('srcLocation',String(f.url));form.set('srcType',type);form.set('srcAux',String(f.resolver_url||''));
  if(f.name||!initial.srcName.trim())form.set('srcName',name);
  if(!saveNow){message(said.ok(tr('Adresse reçue du téléphone · vérifier puis enregistrer','Address received from the phone · check, then save')));return;}
  if(form.get().sourceBusy)return;
  form.set('sourceBusy','add');form.set('sourceActionResult',null);message(tr('Validation et ajout de la source reçue du téléphone…','Checking and adding the source from the phone…'));
  try {
    const id=String(initial.srcId||`${type}-${Date.now().toString(36)}`).trim();
    const cfg:any={id,name,type,url:String(f.url)};if(type==='manifest'&&f.resolver_url)cfg.resolver_url=String(f.resolver_url);
    const added=await ops.actionRpc('validate_and_add_source_config',[cfg],tr('Ajout de la source','Adding the source'),30000);
    if(!form.current(token))return;
    form.set('sourceActionResult',added||{ok:false,error:tr('Réponse vide','Empty answer')});
    if(!added?.ok){message(said.error(added?.error||tr('Source refusée','Source refused')));return;}
    message(said.ok(tr(`Source reçue, testée et ajoutée${added.count!=null?` · ${added.count} ${added.count>1?'entrées':'entrée'}`:''}`,`Source received, tested and added${added.count!=null?` · ${added.count} ${added.count>1?'entries':'entry'}`:''}`)));
    await ops.refresh();if(form.current(token))form.set('nextView','sources');
  }finally{if(form.current(token))form.set('sourceBusy','');}
}
