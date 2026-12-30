import { catalogHere } from './catalogHere';
import { playCatalogGame } from './catalogPlay';
import { followForgotten, forgetGone } from './forgetGone';
import { said, tr } from './i18n';
import { focusTransferRow } from './storeEntryFocus';
import { updateByHand } from './updateByHand';

/** « Jouer » on a game the console has by another way (installed by Steam, a shortcut of the library): started there, else its page. */
export function playThere(app: number, title: string, ctx: any): void {
  if (ctx.runSteamShortcut?.(app)) ctx.setMsg(said.ok(tr(`Lancement de ${title || 'ce jeu'}…`, `Starting ${title || 'this game'}…`))); else ctx.Navigation?.Navigate?.(`/library/app/${app}`);
}
/** « Jouer » from a tile: the game's own start, where the console has it; its sheet when it cannot. `read`: its catalogue entry. */
export async function playTile(card: any, ctx: any, read: () => Promise<any>, open: () => unknown): Promise<void> {
  const at = await catalogHere(card, ctx.hereReaders);
  if (at) { playThere(at.app, card.title, ctx); return; }
  const entry = await read().catch(() => null), r = entry?.installed ? await playCatalogGame(entry, ctx) : null;
  if (r) ctx.setMsg(r.ok ? said.ok(r.text) : said.error(r.text));
  if (!r?.ok) open();
}
/** « Actualiser les informations » of a sheet: the game's facts asked again of IGDB and PCGamingWiki (no installation). '' once done — or
 * when the sheet shows another game by then —, else why not. */
export async function refreshFacts(id: string, ctx: any, still: () => boolean, show: (fresh: any) => void): Promise<string> {
  const res = await ctx.actionRpc('enrich_catalog_external', [id], tr('Informations du jeu', 'Game information'), 80000);
  if (!still()) return '';
  if (!res?.ok) return String(res?.error || tr('Aucune correspondance fiable', 'No reliable match'));
  const fresh = await ctx.passiveRpc('get_catalog_entry', [id], 20000).catch(() => null);
  if (fresh?.id === id && still()) show(fresh);
  window.dispatchEvent(new CustomEvent('gamedeck-catalog-changed', { detail: { id, reason: 'metadata' } }));
  return '';
}
/** What the sheet of an installed game does the same from the Selection and from « Tous les jeux »: « Jouer », its update set
 * aside or asked back, a version picked by hand, the game taken off the list when its files are gone. `still`: the sheet still shows
 * this game; `show`: the entry read again; `played`: Steam starts it (after
 * « Quitter », back on this sheet); `repair`: where a game whose files are not whole is put right. */
export function catalogSheetActs({ entry, working, setWorking, setError, ctx, still, show, played, repair }: { entry: any; working: boolean; setWorking: (on: boolean) => void; setError: (text: string) => void; ctx: any; still: () => boolean; show: (fresh: any, gone?: boolean) => void; played: () => void; repair?: (entry: any) => Promise<void> }) {
  const { actionRpc, setMsg } = ctx;
  const once = (act: () => Promise<void>) => async () => { if (!entry || working) return; setWorking(true); setError(''); try { await act(); } finally { setWorking(false); } };
  const again = async () => {
    const fresh = await actionRpc('get_catalog_entry', [entry.id], tr('Fiche du jeu', 'Game details'), 15000).catch(() => null);
    if (fresh?.id === entry.id && still()) show(fresh);
  };
  return {
    play: once(async () => {
      const r = await playCatalogGame(entry, ctx);
      if (r.ok) { if (r.via === 'steam' && ctx.storeMode) played(); setMsg(said.ok(r.text)); return; }
      setError(r.text); if (r.repair) await repair?.(entry);
    }),
    /** Not offered, not started by an automatic update (core/update_decline), or asked back. */
    setAside: once(async () => {
      const back = !entry.update_available && !!entry.update_declined, r = await actionRpc('set_catalog_update_aside', [entry.id, !back], tr('Mise à jour', 'Update'), 20000).catch(() => null);
      if (!r?.ok) { setError(String(r?.error || tr('La mise à jour n’a pas pu être écartée.', 'The update could not be set aside.'))); return; }
      await again();
      setMsg(said.ok(back ? tr('La mise à jour est de nouveau proposée.', 'The update is offered again.') : tr(`La version ${r.declined} n’est plus proposée.`, `Version ${r.declined} is no longer offered.`)));
      // Steam's side of the Catalogue reads its rows again: the collection « Catalogue · mises à jour », the badge of the game's tile
      void Promise.resolve(ctx.refreshCatalogCache?.()).catch(() => {});
    }),
    pickVersion: once(async () => {
      const r = await updateByHand(entry, actionRpc, ctx.confirmAction);
      if (!r) return;
      if (!r.ok) { setError(String(r.error)); return; }
      if (r.queued) { setMsg(said.ok(tr('Mise à jour ajoutée · suivi dans Téléchargements', 'Update added · track it in Downloads'))); focusTransferRow(r.job_id); ctx.setView('downloads'); void Promise.resolve(ctx.refresh?.()).catch(() => {}); return; }
      await again(); setMsg(said.ok(tr('Mise à jour terminée', 'Update complete')));
      void Promise.resolve(ctx.refreshCatalogCache?.()).catch(() => {});
    }),
    /** « Retirer de la liste » (forgetGone); the sheet then offers the install. */
    forget: once(async () => {
      const r = await forgetGone(entry.installed_game_id, entry.title, actionRpc, ctx.confirmAction);
      if (!r) return; if (!r.ok) { setError(r.text); return; }
      const fresh = await followForgotten(entry.id, actionRpc, ctx); setMsg(said.ok(r.text));
      if (still()) show(fresh, true);
    }),
  };
}
