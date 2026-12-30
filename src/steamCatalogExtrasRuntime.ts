import { useEffect, useState } from 'react';
import { sanitizeFrontendError } from './core/frontendError';
import { openPairing, pickFolder, promptControllerText } from './controllerUx';
import type { CatalogGame } from './steamCatalogState';
import { rpc, safeRpc } from './steamCatalogState';
import { syncCatalogShortcut } from './steamCatalogSync';
import { tr, said } from './core/i18n';
import { chooseAndLink, linkSteamGame, type LinkResult } from './core/steamGameLinkOpen';

export function useCatalogExtras(g: CatalogGame, onRefresh: (x: CatalogGame) => void, autoDiagnose = false) {
  const [data, setData] = useState<any>(null);
  const [savePath, setSavePath] = useState('');
  const [storeId, setStoreId] = useState(String(g.store_appid || ''));
  const [dlcs, setDlcs] = useState<any[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState('');
  const [metadataDiagnostic, setMetadataDiagnostic] = useState<any>(null);
  const [updateHistory, setUpdateHistory] = useState<any>({items:[],manifests:[]});

  const load = async () => {
    try {
      const x = await rpc('get_catalog_extras')(g.id);
      setData(x); setSavePath(x?.config?.save_path || ''); setSelected(x?.config?.dlcs || []);
      if(g.installed){try{const h=await rpc('get_catalog_update_backups')(g.id)||{};setUpdateHistory({items:Array.isArray(h?.history)?h.history:[],manifests:Array.isArray(h?.manifests)?h.manifests:[]});}catch{setUpdateHistory({items:[],manifests:[]});}}
    } catch (e: any) { setMsg(sanitizeFrontendError(e)); }
  };
  useEffect(() => { void load(); }, [g.id]);

  const refresh = async () => {
    const x = await rpc('get_catalog_entry')(g.id);
    if (x) onRefresh(x);
    await load();
    return x;
  };
  const finishEnrich = async (ok: boolean) => {
    const fresh = await refresh();
    if (ok && fresh?.steam_appid) {
      const synced=await syncCatalogShortcut(fresh,true,true);
      if(synced?.ok===false){setMsg(said.error(tr('Informations enregistrées, mais images non appliquées à Steam · ','Details saved, but images not applied to Steam · '))+(synced?.error||tr('erreur inconnue','unknown error')));return false;}
    }
    return true;
  };
  /** The link asked by the player and what it did: the message, and the game as it now is. */
  const linked = (r: LinkResult) => {
    setMsg(r.message);
    if (!r.linked) return;
    setStoreId(String(r.game?.store_appid || '')); if (r.game) onRefresh(r.game);
  };
  const chooseGame = async (first?: any[]) => {
    try { setBusy(tr('Choix du jeu…','Choosing the game…')); linked(await chooseAndLink(g, first)); }
    catch (e: any) { setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error')))); }
    finally { setBusy(''); }
  };
  const externalEnrich = async () => {
    try {
      setBusy(tr('Recherche des infos hors Steam…','Looking for info outside Steam…'));
      const r = await rpc('enrich_catalog_external')(g.id);
      setMsg(r?.ok ? said.ok(tr(`Infos ${r.source === 'igdb' ? 'IGDB' : 'PCGamingWiki'} appliquées`,`${r.source === 'igdb' ? 'IGDB' : 'PCGamingWiki'} info applied`))+`${r.name ? ' · ' + r.name : ''}${r.steam_appid ? ' · ' + tr('numéro Steam ','Steam number ') + r.steam_appid : ''}` : said.error(r?.error || tr('Aucune correspondance','No match')));
      await finishEnrich(!!r?.ok);
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error')))); }
    finally { setBusy(''); }
  };
  const autoEnrich = async () => {
    try {
      setBusy(tr('Recherche Steam…','Searching Steam…'));
      const r = await rpc('auto_match_catalog_store')(g.id);
      if (r?.matched) {
        setStoreId(String(r.store_appid || ''));
        setMsg(r?.metadata_deferred ? said.ok(tr(`${r.metadata?.name || 'Jeu'} associé · détails Steam différés (limite API)`,`${r.metadata?.name || 'Game'} matched · Steam details postponed (API limit)`)) : said.ok(tr(`${r.metadata?.name || 'Jeu'} associé (${Math.round((r.metadata?.match_score || 0) * 100)} %)`,`${r.metadata?.name || 'Game'} matched (${Math.round((r.metadata?.match_score || 0) * 100)}%)`)));
      } else if (r?.rate_limited) setMsg(said.busy(tr(`Steam limite les requêtes · réessayer dans ~${r.retry_after || 30}s`,`Steam is limiting requests · try again in ~${r.retry_after || 30}s`)));
      else if (r?.needs_review) return void await chooseGame(r.suggestions);   // no sure match: the player picks among what Steam found
      else setMsg(said.error(r?.error || tr('Aucune correspondance','No match')));
      await finishEnrich(!!r?.matched);
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error')))); }
    finally { setBusy(''); }
  };
  const enrich = async () => {
    try {
      setBusy(tr('Métadonnées Steam…','Steam metadata…'));
      const id = Number(storeId || 0);
      // Another number than the one linked: said first, with the other game's name when the two would become one
      if (id && id !== Number(g.store_appid || 0)) return linked(await linkSteamGame(g, id, tr(`le jeu n° ${id}`,`game no. ${id}`)));
      const r = await rpc('enrich_catalog_store')(g.id, id);
      setMsg(r?.ok ? said.ok(tr('Métadonnées Steam appliquées','Steam metadata applied')) : r?.rate_limited ? said.busy(tr(`Steam limite les requêtes · ~${r.retry_after || 30}s`,`Steam is limiting requests · ~${r.retry_after || 30}s`)) : said.error(r?.error || tr('Échec','Failed')));
      await finishEnrich(!!r?.ok);
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error')))); }
    finally { setBusy(''); }
  };
  const sgdbEnrich = async () => {
    try {
      setBusy('SteamGridDB…');
      const r = await safeRpc('enrich_catalog_sgdb', g.id);
      setMsg(r?.ok ? said.ok(tr(`SteamGridDB : ${r.name || 'image'} · ${Math.round((r.score || 0) * 100)} %`,`SteamGridDB: ${r.name || 'image'} · ${Math.round((r.score || 0) * 100)}%`)) : said.error(r?.error || tr('Échec','Failed')));
      await finishEnrich(!!r?.ok);
    } finally { setBusy(''); }
  };

  const diagnoseMetadata = async (repair = false) => {
    try {
      setBusy(repair ? tr('Réparation métadonnées…','Repairing metadata…') : tr('Diagnostic métadonnées…','Metadata diagnostics…'));
      const r = await safeRpc('get_catalog_metadata_diagnostic', g.id, true, repair);
      setMetadataDiagnostic(r);
      const providerNames = Object.entries(r?.providers || {}).filter(([, v]: any) => v?.reason === 'accepted').map(([k]) => k);
      setMsg(r?.ok ? `${repair ? said.ok(tr('Réparation','Repair')) : said.ok(tr('Diagnostic','Diagnostics'))} · ${r.reason || tr('terminé','done')}${providerNames.length ? ' · ' + providerNames.join(', ') : ''}` : said.error(r?.error || tr('Échec','Failed')));
      if (repair && r?.ok) await finishEnrich(true);
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error')))); }
    finally { setBusy(''); }
  };
  useEffect(() => { if (autoDiagnose) void diagnoseMetadata(false); }, [g.id, autoDiagnose]);

  const editStoreId = async () => {
    const v = await promptControllerText(
      tr('Numéro du Magasin Steam','Steam Store number'),
      tr('Saisie à la main. Mieux vaut la reconnaissance automatique ou la page Steam envoyée depuis le téléphone.','Entry by hand. Automatic recognition or the Steam page sent from the phone works better.'),
      storeId,
      tr('Ex. 123456','e.g. 123456'),
    );
    if (v === null) return;
    const clean = String(v).trim();
    if (clean && !/^\d+$/.test(clean)) { setMsg(said.error(tr('Numéro Steam invalide','Invalid Steam number'))); return; }
    setStoreId(clean);
  };
  const chooseSavePath = async () => {
    const start = savePath || String((g as any)?.install_dir || '') || '/';
    const v = await pickFolder(start);
    if (v) setSavePath(v);
  };

  const pairSteamPage = async () => {
    const r = await openPairing('steam_store_url', tr('Page du Magasin Steam','Steam Store page'));
    if (r?.ok && r.fill?.appid) { setStoreId(String(r.fill.appid)); setMsg(said.ok(tr(`Numéro Steam ${r.fill.appid} reçu · « Métadonnées Steam » pour l’appliquer`,`Steam number ${r.fill.appid} received · “Steam metadata” applies it`))); }
  };
  const loadDlcs = async () => {
    try {
      setBusy(tr('Lecture des DLC…','Reading the DLC…'));
      const r = await safeRpc('get_catalog_dlcs',g.id);
      if (r?.ok) { setDlcs(r.dlcs || []); setSelected(r.selected || []); setMsg(`${(r.dlcs || []).length} ${((r.dlcs || []).length)>1?tr('DLC détectés','DLC found'):tr('DLC détecté','DLC found')}`); }
      else setMsg(said.error(r?.error || tr('Échec','Failed')));
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error')))); }
    finally { setBusy(''); }
  };
  const toggle = async (id: string) => {
    const next = selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id];
    setSelected(next);const r=await safeRpc('update_catalog_extras',g.id,{dlcs:next});if(r?.ok===false)setMsg(said.error(r?.error||tr('DLC non enregistré','DLC not saved')));
  };
  const applyDlcs = async () => {
    setBusy(tr('Application des DLC…','Applying the DLC…'));
    try { const r = await safeRpc('apply_catalog_dlcs', g.id); setMsg(r?.ok ? said.ok(tr('DLC appliqués','DLC applied')) : said.error(r?.error || tr('Échec','Failed'))); }
    finally { setBusy(''); }
  };
  const saveCloudPath = async () => {
    const r = await safeRpc('update_catalog_extras', g.id, { save_path: savePath });
    setMsg(r?.ok === false ? said.error(r.error || tr('Échec','Failed')) : said.ok(tr('Chemin enregistré','Path saved')));
  };
  const cloud = async (dir: string) => {
    try {
      setBusy(dir === 'pull' ? tr('Téléchargement cloud…','Cloud download…') : tr('Envoi cloud…','Cloud upload…'));
      const saved=await safeRpc('update_catalog_extras',g.id,{save_path:savePath});
      if(saved?.ok===false){setMsg(said.error(saved?.error||tr('Chemin cloud non enregistré','Cloud path not saved')));return;}
      const r = await safeRpc('catalog_cloud_sync',g.id,dir);
      setMsg(r?.ok ? said.ok(tr('Synchronisation cloud terminée','Cloud sync done')) : said.error(r?.error || tr('Échec','Failed')));
    } catch (e: any) { setMsg(said.error(sanitizeFrontendError(e?.message || e || tr('Erreur','Error')))); }
    finally { setBusy(''); }
  };
  /** The choice picked in the menu — the button used to move to the next of three at each press. */
  const setAutoUpdate = async (next: string) => {
    if(!['inherit','on','off'].includes(next)||next===String(data?.config?.auto_update||'inherit'))return;
    const r=await safeRpc('update_catalog_extras',g.id,{auto_update:next});
    if(r?.ok===false){setMsg(said.error(r?.error||tr('Réglage impossible','Could not change the setting')));return;}
    await load();
    setMsg(next==='on'?said.ok(tr('Mises à jour automatiques forcées pour ce jeu','Automatic updates forced for this game')):next==='off'?said.ok(tr('Mises à jour automatiques désactivées pour ce jeu','Automatic updates turned off for this game')):said.ok(tr('Ce jeu suit le réglage global des mises à jour','This game follows the general update setting')));
  };

  return { chooseGame, data, savePath, setSavePath, storeId, setStoreId, dlcs, selected, msg, busy, metadataDiagnostic, diagnoseMetadata, externalEnrich, autoEnrich, enrich, sgdbEnrich, editStoreId, chooseSavePath, pairSteamPage, loadDlcs, toggle, applyDlcs, saveCloudPath, cloud, setAutoUpdate, updateHistory };
}
