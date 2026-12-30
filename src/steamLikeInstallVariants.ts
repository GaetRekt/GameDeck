import { useEffect, useState } from 'react';
import { METHOD_LOOKUP_TEXT, sourceTransport } from './steamLikeMetadata';
import { lookupVariants } from './steamLikeVariantLookup'; import { recommendedMethod } from './core/recommendedMethod'; import { plainProblem } from './core/releaseListContext';

function normalizeAdvertisedMethod(value:any):string{
  const raw=String(value||'').trim().toLowerCase();
  if(['torrent','magnet','torrent-url','torrent_file'].includes(raw))return 'torrent';
  if(['direct','http','https','hoster','aria2','resolver','runtime'].includes(raw))return 'direct';
  if(raw==='local')return 'local';
  return '';
}
export function advertisedInstallTransports(src:any):string[]{
  const summary=src?.download_options_summary||{};
  const methods=Array.isArray(summary?.methods)?summary.methods:[];
  const out:string[]=[];
  for(const raw of methods){const m=normalizeAdvertisedMethod(raw);if(m&&!out.includes(m))out.push(m);}
  const base=sourceTransport(src);if(base!=='unknown'&&!out.includes(base))out.unshift(base);
  return out;
}

export function useInstallVariants(src:any, idx:number, filterTransport:string, enabled=true){
  const [variantRows,setVariantRows]=useState<any[]>([]);
  const [variantId,setVariantId]=useState('');
  const [variantBusy,setVariantBusy]=useState(false);
  const [variantError,setVariantError]=useState('');
  const [variantAttempt,setVariantAttempt]=useState(0);
  const [methodConfirmed,setMethodConfirmed]=useState(true);
  const [loadedKey,setLoadedKey]=useState('');
  const [transportChoice,setTransportChoice]=useState('');
  const [variantWarming,setVariantWarming]=useState(false);
  const sourceKey=JSON.stringify([src?.provider,src?.id,src?._gsh_list_context?.canonical_game_id,src?._gsh_list_context?.catalog_revision,src?._gsh_list_context?.source_id,src?._gsh_list_context?.client_domain,src?._gsh_list_context?.execution_revision,src?.source_identity?.state,src?.source_identity?.configured_origin,src?.source_identity?.published_source_id]);
  const baseTransport=sourceTransport(src);
  const manifestSchema=String(src?.manifest_schema||'');
  const advertisedTransports=advertisedInstallTransports(src);
  const summary=src?.download_options_summary||{}, structuredAlternatives=Number(summary?.option_count||0)>1 || advertisedTransports.length>1 || (Array.isArray(src?.download_packages)&&src.download_packages.reduce((n:number,p:any)=>n+(Array.isArray(p?.methods)?p.methods.length:0),0)>1);
  // A row can advertise Direct + Torrent while its preferred/base transport is
  // already concrete. That is still a choice, not a fully-resolved install method.
  const alreadyConcrete=!!String(src?.gsh_method_id||src?.variant_id||'').trim(), needsMethodLookup=!alreadyConcrete && (manifestSchema==='gamesourcehub-index-v1' || (manifestSchema==='gamesourcehub-manifest-v1' && (baseTransport==='unknown'||structuredAlternatives)));

  useEffect(()=>{
    let alive=true;
    setVariantRows([]);setVariantId('');setVariantError('');setLoadedKey('');setTransportChoice('');setVariantWarming(false);
    setMethodConfirmed(!(needsMethodLookup||advertisedTransports.length>1));
    if(!enabled||!needsMethodLookup||!src?.provider||!src?.id){setVariantBusy(false);return()=>{alive=false;};}
    setVariantBusy(true);
    const job=lookupVariants(src,variantAttempt>0,(on)=>{if(alive)setVariantWarming(on);});
    void job.promise.then((r:any)=>{
      if(!alive)return;
      const detailed=!Array.isArray(r)&&r&&typeof r==='object';
      const list=(detailed&&Array.isArray(r.items)?r.items:Array.isArray(r)?r:[]).filter(Boolean);
      setVariantRows(list);setLoadedKey(sourceKey);
      if(list.length===1){setVariantId(String(list[0]?.id||''));setTransportChoice(sourceTransport(list[0]));setMethodConfirmed(true);}
      else if(list.length>1){const pick=recommendedMethod(list);setVariantId(pick?String(pick.id):'');setMethodConfirmed(!!pick);}   // The most reliable, one A
      else{setMethodConfirmed(false);if(detailed&&r?.error)setVariantError(plainProblem(r.error));else setVariantError(METHOD_LOOKUP_TEXT.none);}
    }).catch(()=>{if(alive){setMethodConfirmed(false);setVariantError(METHOD_LOOKUP_TEXT.failed);}}).finally(()=>{if(alive){setVariantBusy(false);setVariantWarming(false);}});
    return()=>{alive=false;job.cancel();};
  },[idx,sourceKey,needsMethodLookup,variantAttempt,enabled]);

  const transportGate=transportChoice||filterTransport;
  const matchingRows=loadedKey===sourceKey?variantRows.filter((v:any)=>(!v?.base_id||String(v.base_id)===String(src?.id||''))&&((!transportGate||transportGate==='*')||sourceTransport(v)===transportGate)):[];
  const variantKey=JSON.stringify(matchingRows.map((v:any)=>String(v?.id||'')));
  useEffect(()=>{
    const current=matchingRows.find((v:any)=>String(v?.id||'')===variantId);
    if(matchingRows.length===1){setVariantId(String(matchingRows[0].id||''));setMethodConfirmed(true);}
    else if(!current){const pick=recommendedMethod(matchingRows);setVariantId(pick?String(pick.id):'');setMethodConfirmed(!!pick);}
  },[filterTransport,transportChoice,variantKey]);

  const selectedVariant=matchingRows.find((v:any)=>String(v?.id||'')===variantId);
  return {needsMethodLookup,variantWarming,variantRows:matchingRows,allVariantRows:loadedKey===sourceKey?variantRows:[],variantId,setVariantId,variantBusy,variantError,variantAttempt,setVariantAttempt,methodConfirmed,setMethodConfirmed,selectedVariant,advertisedTransports,transportChoice,setTransportChoice};
}
