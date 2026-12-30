import type { CatalogGame } from './steamCatalog';

export function sourceDisplayName(s:any): string {
  const candidates=[s?.origin_source,s?.release_store,s?.provider];
  for(const raw of candidates){
    const v=String(raw||'').trim(); if(!v)continue;
    const low=v.toLowerCase();
    if(/^\d+$/.test(v) || ['manifest','gamesourcehub','source','unknown'].includes(low))continue;
    if(low.includes('gog'))return 'GOG'; if(low.includes('itch'))return 'ITCH';
    if(low.includes('forge'))return 'FJ'; if(low.includes('local'))return 'LOCAL';
    if(low.includes('hydra'))return 'HYDRA'; if(low.includes('steamrip'))return 'STEAMRIP';
    if(low.includes('fitgirl'))return 'FITGIRL'; if(low.includes('dodi'))return 'DODI';
    if(low.includes('online')&&low.includes('fix'))return 'ONLINE-FIX';
    return v.replace(/[^A-Za-z0-9._ -]/g,'').slice(0,10).toUpperCase() || 'GD';
  }
  return 'GD';
}
export function providerLabel(g: CatalogGame) { return sourceDisplayName(g.sources?.[0]); }
