import { tr } from './i18n';
/** One line under the title of a game's information page: how it is played with others (* « Multijoueur · Online-Fix · jusqu'à N »). Before, that was four separate rows further down
 * the page (« Comment jouer »). Only what the metadata and the sources announce: nothing is said when nothing is. */
const ONLINE_FIX=/online[\s_-]?fix/i;

export function playTogetherLabel(data:any):string{
  const sources=Array.isArray(data?.sources)?data.sources:[];
  const onlineFix=sources.some((s:any)=>s?.online_fix_available===true||s?.online_play?.network_fix==='online_fix'||ONLINE_FIX.test(String(s?.origin_source||s?.source_id||s?.source||'')));
  const parts:string[]=[];
  if(data?.multi===true)parts.push(tr('Multijoueur','Multiplayer'));
  if(data?.coop===true)parts.push(tr('Coopération','Co-op'));
  if(data?.splitscreen===true)parts.push(tr('Écran partagé','Split screen'));
  if(onlineFix)parts.push(tr('En ligne avec correctif','Online with a patch'));   // What it allows, not the group's name
  if(!parts.length)return '';  // a number of players alone does not say the game is played together
  const players=Math.floor(Number(data?.maxPlayers||0));
  if(Number.isFinite(players)&&players>1&&players<=1000)parts.push(tr(`jusqu’à ${players} joueurs`,`up to ${players} players`));
  return parts.join(' · ');
}

/** The same line for a game as the Store holds it — a catalogue card, what a sheet added to it, its enrichment —
 * so that the Store's page and the page opened from Steam say the same thing of one game. */
export function playTogetherOfCard(card:any,enriched?:any):string{
  const objects=[enriched,enriched?.enrichment,card,card?.enrichment];
  const pick=(key:string)=>{for(const o of objects){const v=o?.[key];if(v!=null&&v!=='')return v;}return undefined;};
  const md=pick('multiplayer_details'),details=md&&typeof md==='object'?md:{},modes=pick('game_modes');
  const count=(v:any)=>{const n=Number(v||0);return Number.isFinite(n)?n:0;};
  return playTogetherLabel({sources:Array.isArray(enriched?.sources)?enriched.sources:Array.isArray(card?.sources)?card.sources:[],
    multi:pick('multiplayer')===true,coop:pick('coop')===true,
    splitscreen:details.splitscreen===true||(Array.isArray(modes)&&modes.some((m:any)=>/split screen/i.test(String(m)))),
    maxPlayers:Math.max(0,...['onlinemax','offlinemax','onlinecoopmax','offlinecoopmax'].map(k=>count(details[k])),count(pick('multi_slots')),count(pick('coop_slots')))});
}
