import { useState } from 'react';
import { Focusable, PanelSectionRow } from '@decky/ui';
import { tr } from './i18n';

/** What pressing a candidate does, before its file name: « setup.exe » alone did not say it starts the installer again. */
/** `launcher`: the setup has already run; the program chosen now starts the game, it installs nothing (Dead Cells). */
export function candidateLabel(c:any,retry=false,launcher=false){
  const action=String(c?.kind||'').includes('installer')?(retry?tr('Relancer l’installeur','Run the installer again'):tr('Lancer l’installeur','Run the installer')):launcher?tr('Lancer le jeu avec ce programme','Start the game with this program'):tr('Installer avec ce programme','Install with this program');
  return `${c?.recipe_match?'★ ':''}${action} · ${String(c?.name||'')}`;
}

export function InstallerRuntimeChoice({candidates,compat,ButtonItem,onChoose,busy=false,retry=false,launcher=false}:{candidates:any[];compat:any[];ButtonItem:any;busy?:boolean;retry?:boolean;launcher?:boolean;onChoose:(candidate:any,runner:string,tool:string)=>Promise<void>}) {
  const [runner,setRunner]=useState('auto'),[tool,setTool]=useState('');
  const installable=candidates.filter(c=>c.installable!==false),ignored=candidates.length-installable.length;
  const windows=installable.some(c=>String(c.kind).startsWith('windows-'));
  const runners=['auto','proton','wine','umu'],names:any={auto:tr('Automatique · préférences du Catalogue','Automatic · Catalog preferences'),proton:'Proton',wine:'Wine',umu:'UMU'};
  const tools=['',...compat.map(x=>String(x.path||'')).filter(Boolean)];
  const next=(values:string[],value:string)=>values[(values.indexOf(value)+1)%values.length];
  // Steam's dropdown closes QAM on selection, unmounting both the job and this state.
  // These finite choices stay inside our panel and retain native theme/navigation.
  return <>
    {windows&&!busy&&<PanelSectionRow><Focusable flow-children="column" style={{width:'100%',display:'flex',flexDirection:'column',gap:8}}>
      <ButtonItem layout="below" data-gd-installer-runner aria-label={tr('Runtime de l’installeur','Installer runtime')}
        description={tr('Appuyer pour passer au runtime suivant. Ce choix concerne uniquement cet essai.','Press to switch to the next runtime. This choice only applies to this try.')}
        onClick={()=>{const value=next(runners,runner);setRunner(value);if(!['proton','umu'].includes(value))setTool('');}}>
        {tr(`Runtime de l’installeur : ${names[runner]||names.auto}`,`Installer runtime: ${names[runner]||names.auto}`)}
      </ButtonItem>
      {['proton','umu'].includes(runner)&&<ButtonItem layout="below" data-gd-installer-tool aria-label={tr('Version Proton de l’installeur','Installer Proton version')}
        disabled={tools.length<2} aria-disabled={tools.length<2||undefined}
        description={tools.length<2?tr('Aucun autre outil détecté.','No other tool found.'):tr('Appuyer pour choisir la version Proton suivante.','Press to pick the next Proton version.')}
        onClick={()=>setTool(next(tools,tool))}>
        {tr(`Version Proton : ${tool?(compat.find(x=>x.path===tool)?.name||tool):'Automatique · Proton préféré'}`,`Proton version: ${tool?(compat.find(x=>x.path===tool)?.name||tool):'Automatic · preferred Proton'}`)}
      </ButtonItem>}
      <div style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.7}}>{tr('Les fichiers déjà téléchargés et le préfixe sont conservés après un arrêt ; le préfixe dépend du runtime choisi.','Downloaded files and the prefix are kept after a stop; the prefix depends on the chosen runtime.')}</div>
    </Focusable></PanelSectionRow>}
    {ignored>0&&<PanelSectionRow><div style={{fontSize:'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))',opacity:.7}}>{tr(`${ignored} ${ignored>1?'outils auxiliaires':'outil auxiliaire'} hors des choix de jeu.`,`${ignored} helper ${ignored>1?'tools':'tool'} left out of the game choices.`)}</div></PanelSectionRow>}
    {installable.slice(0,15).map(c=><PanelSectionRow key={c.path}>
      <ButtonItem layout="below" aria-disabled={busy||undefined} style={{opacity:busy?.55:1}} description={`${busy?tr('Installation en cours · action indisponible · ','Installing · action unavailable · '):''}${c.kind} · ${c.relative}${c.installer_component_policy?.message?` · ${c.installer_component_policy.message}`:''}`}
        onClick={()=>{if(!busy)return onChoose(c,runner,['proton','umu'].includes(runner)?tool:'');}}>{candidateLabel(c,retry,launcher)}</ButtonItem>
    </PanelSectionRow>)}
  </>;
}
