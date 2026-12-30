import {useEffect,useState} from 'react';
import {TextField} from '@decky/ui';
import {SettingsControl} from './settingsControl';
import {tr} from './i18n';
import {CxField} from '../ui/gd';

/** A manual path remains a draft until the existing backend validator accepts it. */
export function InstallRootField({value,save}:{value:string;save:(path:string,message:string)=>Promise<boolean>}) {
  const [draft,setDraft]=useState(value||'');
  useEffect(()=>setDraft(value||''),[value]);
  return <div style={{width:'100%',minWidth:0}}>
    <CxField><TextField label={tr('Chemin manuel (avancé)','Manual path (advanced)')} value={draft} onChange={(event:any)=>setDraft(String(event.target.value))}/></CxField>
    <SettingsControl layout="below" description={tr('Valide le chemin avant de le sauvegarder. Saisir un chemin ne déplace aucun jeu.','Checks the path before saving it. Typing a path moves no game.')}
      onClick={()=>save(draft,tr('Chemin manuel enregistré','Manual path saved'))}>{tr('Enregistrer le chemin manuel','Save the manual path')}</SettingsControl>
  </div>;
}
