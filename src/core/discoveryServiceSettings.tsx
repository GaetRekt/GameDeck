import { useEffect, useState } from 'react';
import { TextField } from '@decky/ui';
import { SettingsControl } from './settingsControl';
import { tr } from './i18n';
import { CxField, gdFont, said } from '../ui/gd';

export function DiscoveryServiceSettings({ value, persist }: { value:string; persist:(patch:any,message:string)=>Promise<boolean> }) {
  const [draft,setDraft] = useState(value || ''), [busy,setBusy] = useState(false);
  useEffect(() => setDraft(value || ''),[value]);
  const save = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const ok = await persist({gsh_discovery_url:draft},said.ok(tr('Adresse du catalogue en ligne enregistrée','Online catalog address saved')));
      if (ok) window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed'));
    } finally { setBusy(false); }
  };
  return <div style={{display:'flex',flexDirection:'column',gap:10,width:'100%'}}>
    <div style={{fontSize:gdFont.meta,opacity:.75,lineHeight:1.5}}>{tr('Parcourir le catalogue en ligne et les suggestions de la recherche Steam sans télécharger de catalogue complet. Sans adresse, elle est trouvée depuis vos sources.','Browse the online catalog and Steam search suggestions without downloading a full catalog. Without an address, it is found from your sources.')}</div>
    {/* No keyboard needed — an empty address keeps the detection from the sources (one press). */}
    <SettingsControl aria-disabled={busy || !value || undefined} description={value ? undefined : tr('En service.','In use.')} onClick={async () => { if (busy || !value) return; setBusy(true); try { await persist({gsh_discovery_url:''},said.ok(tr('Détection depuis les sources rétablie','Detection from your sources restored'))); } finally { setBusy(false); } }}>{tr('Détecter depuis mes sources','Detect from my sources')}</SettingsControl>
    <CxField><TextField label={tr('Adresse du catalogue en ligne','Online catalog address')} value={draft} onChange={(event:any)=>setDraft(String(event.target.value))}/></CxField>
    <SettingsControl aria-disabled={busy || undefined} onClick={save}>{busy?tr('Enregistrement…','Saving…'):tr('Enregistrer l’adresse','Save the address')}</SettingsControl>
    <div style={{fontSize:gdFont.meta,opacity:.65}}>{tr('Une adresse https, sans identifiant. Un jeu annoncé disponible par une source peut manquer sur l’un de ses miroirs.','An https address, with no sign-in. A game a source says is available may be missing from one of its mirrors.')}</div>
  </div>;
}
