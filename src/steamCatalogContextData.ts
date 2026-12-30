import { useEffect, useState } from 'react';
import { readSteamLanguage, steamLanguageLocale } from './core/steamLanguage';
import type { CatalogGame } from './steamCatalogState';
import { rpc } from './steamCatalogState';
import { useGameSheetMetadata } from './core/useGameSheetMetadata';
import { fillSheetMetadata } from './core/gameSheetMetadata';
import { sourceCompanies } from './core/storeSourceFacts';
import { tr } from './core/i18n';

export function formatNewsDate(epoch: number, language='french') {
  if (!epoch) return '';
  try { return new Date(epoch * 1000).toLocaleDateString(steamLanguageLocale(language), { day: '2-digit', month: 'short', year: 'numeric' }); }
  catch { return ''; }
}

function unique(values: any[], limit = 64) {
  const out: string[] = [], seen = new Set<string>(), flattened: any[] = [];
  const push = (value: any) => Array.isArray(value) ? value.forEach(push) : flattened.push(value);
  values.forEach(push);
  for (const raw of flattened) {
    const value = String(raw || '').trim(), key = value.toLocaleLowerCase();
    if (!value || seen.has(key)) continue;
    seen.add(key); out.push(value);
    if (out.length >= limit) break;
  }
  return out;
}


export function useSteamContextData(g: CatalogGame, showWorkshop: boolean) {
  const aid = Number(g.store_appid || 0);
  const remote=useGameSheetMetadata(g);
  const [news, setNews] = useState<any[]>([]);
  const [newsLanguage,setNewsLanguage]=useState(''),[newsError,setNewsError]=useState(''),[newsAttempt,setNewsAttempt]=useState(0);
  const [workshop, setWorkshop] = useState<{ supported: boolean; subscribed: number; downloaded: number; error?: string }>({ supported: false, subscribed: 0, downloaded: 0 });
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let alive = true;
    if (!aid) {
      setNews([]); setLoading(false); setNewsError('');
      return () => { alive = false; };
    }
    setLoading(true);setNewsError('');
    void (async () => {
      try {
        const language=await readSteamLanguage();if(!alive)return;setNewsLanguage(language);
        const n = await rpc('get_catalog_news')(g.id, 4, language);
        if (alive){setNews(n?.ok ? (n.items || []) : []);if(!n?.ok)setNewsError(tr('Les annonces Steam sont temporairement indisponibles.','Steam news is temporarily unavailable.'));}
      } catch { if (alive){setNews([]);setNewsError(tr('Les annonces Steam sont temporairement indisponibles.','Steam news is temporarily unavailable.'));} }
      finally { if (alive) setLoading(false); }
    })();
    return () => { alive = false; };
  }, [g.id, aid,newsAttempt]);

  useEffect(() => {
    if (!aid || !showWorkshop) return;
    let alive = true;
    void (async () => {
      const apps = (window as any).SteamClient?.Apps;
      if (apps) {
        // A Steam API that throws at once used to abort this loader: « Chargement… » forever.
        const subs = typeof apps.GetSubscribedWorkshopItems === 'function' ? (async () => apps.GetSubscribedWorkshopItems(aid))() : Promise.reject(new Error('Workshop API unavailable'));
        const down = typeof apps.GetDownloadedWorkshopItems === 'function' ? (async () => apps.GetDownloadedWorkshopItems(aid))() : Promise.reject(new Error('Workshop API unavailable'));
        const [sr, dr] = await Promise.allSettled([subs, down]);
        if (alive) {
          setWorkshop({
            supported: (sr.status==='fulfilled'&&Array.isArray(sr.value)&&sr.value.length>0)||(dr.status==='fulfilled'&&Array.isArray(dr.value)&&dr.value.length>0),
            subscribed: sr.status === 'fulfilled' && Array.isArray(sr.value) ? sr.value.length : 0,
            downloaded: dr.status === 'fulfilled' && Array.isArray(dr.value) ? dr.value.length : 0,
            error: sr.status === 'rejected' && dr.status === 'rejected' ? tr('Indisponible pour ce compte/jeu','Unavailable for this account/game') : '',
          });
        }
      }
    })();
    return () => { alive = false; };
  }, [aid, showWorkshop]);

  const e = fillSheetMetadata(g.enrichment,remote.presentation,remote.localized);
  const sources = (g.sources || []).filter(Boolean);
  const shots = unique([...(Array.isArray(e.screenshots) ? e.screenshots : []), ...(Array.isArray(e.artworks) ? e.artworks : []), ...sources.flatMap((x: any) => Array.isArray(x?.screenshots) ? x.screenshots : [])], 10).filter((x) => x.startsWith('https://'));
  const dlcs = unique(sources.flatMap((x: any) => Array.isArray(x?.dlcs) ? x.dlcs : []), 64);
  const bonuses = unique(sources.flatMap((x: any) => Array.isArray(x?.bonuses) ? x.bonuses : []), 64);
  const platforms = unique([...(Array.isArray(e.platforms) ? e.platforms : []), ...sources.flatMap((x: any) => Array.isArray(x?.platforms) ? x.platforms : [])], 16);
  const genres = unique(Array.isArray(e.genres) ? e.genres : [], 16);
  const { developers, publishers } = sourceCompanies(e.developers, e.publishers);   // the store's own rule: whole names, each once
  const websites=(Array.isArray(e.websites)?e.websites:[]).filter((x:any)=>x&&/^https:\/\//i.test(String(x.url||''))).slice(0,16);
  const videos=(Array.isArray(e.videos)?e.videos:[]).filter((x:any)=>x&&x.video_id).slice(0,12);
  const pageUrls = unique([...websites.map((x:any)=>x.url),String(e.igdb_url||''),...sources.map((x: any) => x?.page_url || '')], 16).filter((x) => /^https:\/\//i.test(x));
  const sourceNames = unique(sources.map((x: any) => x?.origin_source || x?.provider || ''), 16);
  const ids: Record<string, string> = { ...((g.external_ids && typeof g.external_ids === 'object') ? g.external_ids : {}) };
  for (const src of sources) for (const [k, v] of Object.entries(src?.external_ids || {})) if (v != null && !ids[k]) ids[k] = String(v);
  if (aid) ids.steam_appid = String(aid);
  const minutes = Math.floor(Number(g.playtime_seconds || 0) / 60);
  // What Steam itself counted for this shortcut: shown when GameDeck counted nothing (How to Fish, adopted from Steam).
  // Counted on the shortcut (`steam_appid`), in its details (`nPlaytimeForever`, 220 min); its overview says 0.
  let steamMinutes = 0;try { const w = window as any; for (const id of [Number((g as any).steam_appid || 0), aid]) if (id > 0) steamMinutes = Math.max(steamMinutes, Number(w.appDetailsStore?.GetAppDetails?.(id)?.nPlaytimeForever) || 0, Number(w.appStore?.GetAppOverviewByAppID?.(id)?.minutes_playtime_forever) || 0); } catch {}
  const releaseDate = String(e.release_date || sources.find((x: any) => x?.release_date)?.release_date || '');
  const description = String(e.description || g.description || '').trim();
  const latest = String(g.update_version || sources.find((x: any) => x?.version)?.version || '');
  const hasDlc = sources.some((x: any) => x?.has_dlc) || dlcs.length > 0;
  const allDlcs = sources.some((x: any) => x?.all_dlcs === true);
  const dlcCount = Math.max(0, ...sources.map((x: any) => Number(x?.dlc_count || 0)), dlcs.length);
  const hasBonus = sources.some((x: any) => x?.has_bonus) || bonuses.length > 0;
  const bonusCount = Math.max(0, ...sources.map((x: any) => Number(x?.bonus_count || 0)), bonuses.length);
  const multi = sources.some((x: any) => x?.multiplayer === true) || e.multiplayer === true;
  const coop = sources.some((x: any) => x?.coop === true) || e.coop === true;
  const languageCounts = sources.map((x: any) => Number(x?.language_count || 0)).filter((n: number) => n > 0);
  const languageSupports=Array.isArray(e.language_supports)?e.language_supports:[];
  const languages=unique([...(Array.isArray(e.languages)?e.languages:[]),...languageSupports.map((x:any)=>x?.language||x?.locale||''),...sources.flatMap((x:any)=>Array.isArray(x?.languages)?x.languages:[])],32);
  const languageCount=Math.max(languageCounts.length?Math.max(...languageCounts):0,languages.length);
  const gameModes=unique(Array.isArray(e.game_modes)?e.game_modes:[],12),themes=unique(Array.isArray(e.themes)?e.themes:[],12),perspectives=unique(Array.isArray(e.player_perspectives)?e.player_perspectives:[],8);
  const franchises=unique(Array.isArray(e.franchises)?e.franchises:[],12),collections=unique(Array.isArray(e.collections)?e.collections:[],12),alternativeNames=unique(Array.isArray(e.alternative_names)?e.alternative_names:[],12);
  const md=(e.multiplayer_details&&typeof e.multiplayer_details==='object')?e.multiplayer_details:{};
  const splitscreen=md.splitscreen===true||gameModes.some((x)=>/split screen/i.test(x))||remote.localized?.presentation?.steam_split_screen===true;   // Steam's categories too
  const maxPlayers=Math.max(0,Number(md.onlinemax||0),Number(md.offlinemax||0),Number(md.onlinecoopmax||0),Number(md.offlinecoopmax||0),Number(e.multi_slots||0),Number(e.coop_slots||0));
  const rating=Number(e.total_rating??e.aggregated_rating??e.rating??0),protondb=(e.protondb&&typeof e.protondb==='object')?e.protondb:{};

  return { aid, steamDeck:Number(e.steam_deck||0), steamMinutes, news, newsError, reloadNews:()=>setNewsAttempt(n=>n+1), workshop, loading, metadataState:remote.state, steamLanguage:newsLanguage||remote.language, descriptionMatchesEnglish:e.description===remote.localized?.presentation?.description&&remote.localized?.description_matches_english, officialLanguages:unique(Array.isArray(e.steam_supported_languages)?e.steam_supported_languages:[],40), declaredPlatforms:unique(Array.isArray(e.platforms)?e.platforms:[],16), sources, shots, dlcs, bonuses, platforms, genres, developers, publishers, pageUrls, websites, videos, sourceNames, ids, minutes, releaseDate, description, latest, hasDlc, allDlcs, dlcCount, hasBonus, bonusCount, multi, coop, languageCount, languages, languageSupports, gameModes, themes, perspectives, franchises, collections, alternativeNames, splitscreen, maxPlayers, rating, gameType:String(e.game_type||''), gameStatus:String(e.game_status||''), parentGameId:String(e.parent_game_id||''), igdbUrl:String(e.igdb_url||''), protondb, steamBuild:String(e.steam_build_latest||e.steam_build_posted||''), buildBehind:e.build_behind===true };
}
