import { tr } from './core/i18n';
export type ReleaseVariant='standard'|'hypervisor'|'';
export function releaseVariant(s:any):ReleaseVariant{
  const raw=String(s?.release_variant||'').trim().toLowerCase();
  if(raw==='standard'||raw==='hypervisor')return raw;
  return s?.hypervisor_required===true||s?.hypervisor_bypass===true||s?.launch_requirements?.hypervisor_bypass?'hypervisor':'';
}
export function isHypervisorRelease(s:any):boolean{return releaseVariant(s)==='hypervisor';}
export function hypervisorCpuLabel(s:any):string{
  const raw=s?.hypervisor_cpu_support??s?.launch_requirements?.hypervisor_bypass?.cpu_support;
  const rows=Array.isArray(raw)?raw:(typeof raw==='string'?[raw]:[]);const out:string[]=[];
  for(const value of rows){const v=String(value||'').trim();if(v&&!out.some(x=>x.toLowerCase()===v.toLowerCase()))out.push(v);}
  return out.slice(0,4).join(' + ');
}
export function hypervisorBadges(s:any):string[]{
  if(!isHypervisorRelease(s))return [];
  const out=['HYPERVISOR'];const provider=String(s?.hypervisor_provider||s?.launch_requirements?.hypervisor_bypass?.provider||'').trim();
  if(provider)out.push(provider.toUpperCase().slice(0,32));const cpu=hypervisorCpuLabel(s);if(cpu)out.push(cpu);
  return out;
}
export function hypervisorNotice(s:any):string{
  if(!isHypervisorRelease(s))return '';
  const bits:string[]=[];const provider=String(s?.hypervisor_provider||s?.launch_requirements?.hypervisor_bypass?.provider||'').trim();const cpu=hypervisorCpuLabel(s);
  if(provider)bits.push(provider);if(cpu)bits.push(`CPU ${cpu}`);if(s?.hypervisor_requires_virtualization===true)bits.push(tr('virtualisation requise','virtualization required'));if(s?.hypervisor_requires_reboot===true)bits.push(tr('redémarrage requis','restart required'));if(s?.hypervisor_requires_test_signing===true)bits.push(tr('Test Signing requis','Test Signing required'));
  return tr(`Édition Hypervisor${bits.length?' · '+bits.join(' · '):''}. Vérifier ces conditions avant de l’installer.`,`Hypervisor edition${bits.length?' · '+bits.join(' · '):''}. Check these conditions before installing it.`);
}
export function hypervisorTechnicalRows(s:any):Array<[string,string]>{
  const variant=releaseVariant(s);if(!variant)return [];
  const yn=(v:any)=>typeof v==='boolean'?(v?tr('Oui','Yes'):tr('Non','No')):tr('Inconnu','Unknown'),none=tr('Non fourni','Not given');const provider=String(s?.hypervisor_provider||s?.launch_requirements?.hypervisor_bypass?.provider||'').trim();
  return [[tr('Variante','Variant'),variant==='hypervisor'?'Hypervisor':'Standard'],['Hypervisor provider',provider||none],[tr('CPU supporté','Supported CPU'),hypervisorCpuLabel(s)||none],[tr('Virtualisation','Virtualization'),yn(s?.hypervisor_requires_virtualization)],[tr('Redémarrage','Restart'),yn(s?.hypervisor_requires_reboot)],['Test Signing',yn(s?.hypervisor_requires_test_signing)],[tr('Guide Hypervisor','Hypervisor guide'),s?.hypervisor_guide_url?tr('Disponible (HTTPS)','Available (HTTPS)'):none]];
}
export function sourceReadinessState(s:any):string{
  let raw=String(s?.download_readiness||s?.download_summary?.best_readiness||s?.download_options_summary?.best_readiness||s?.runtime_resolver_status||'').trim().toLowerCase().replace(/-/g,'_');
  if(['interactive_required','browser_required','challenge_required','captcha_required'].includes(raw))raw='interactive';return raw;
}
export function sourceReadinessRank(s:any):number{return {ready:0,runtime:1,resolver:2,interactive:90,broken:100}[sourceReadinessState(s)]??3;}
export function sourceReadinessLabel(s:any):string{
  const state=sourceReadinessState(s);return state==='ready'?tr('Automatique · prêt','Automatic · ready'):state==='runtime'?tr('Automatique · lien obtenu au lancement','Automatic · link fetched at start'):state==='resolver'?tr('Lien vérifié au choix','Link checked when chosen'):state==='interactive'?tr('Vérification sur la page de l’hébergeur','Check on the host’s page'):state==='broken'?tr('Lien indisponible','Link unavailable'):'';
}
