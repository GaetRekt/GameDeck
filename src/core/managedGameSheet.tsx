import { useEffect, useRef, useState } from 'react';
import { StoreAction } from './storeAction';
import { ControllerGrid } from '../controllerGrid';
import { StoreGamePresentation, type SheetVerb } from './storeGamePresentation';
import { STORE_CSS } from './storeTabs';
import { StoreFilterControl, StoreFilterStyles } from './storeFilterControl';
import { storeGameActivity } from './storeGameActivity';
import { catalogGameState } from './catalogGameState';
import { playCatalogGame } from './catalogPlay';
import { said, tr } from './i18n';

/** A game of « Tous les jeux du Catalogue » opens as a real page, the Catalogue's own
 * (StoreGamePresentation): its large picture, its title, its state, « Jouer » (installed) or « Installer » at the head, then
 * the details. It replaces a form (« Retour à la liste », « Favori : non », « Masqué : non », a category that turned at each
 * press, « Ouvrir le jeu installé » last): B goes back where the player was, favourites and hiding are verbs, the category is
 * chosen in a list and the note is kept under « Informations ». */
type Action = 'play' | 'install' | 'update' | 'steam' | 'favorite' | 'hide';

export function ManagedGameSheet({ ctx, game, categoryChoices, onInstall, onOpenInstalled, onClose }: {
  ctx: any; game: any; categoryChoices: string[]; onInstall: () => Promise<void>; onOpenInstalled: (g: any) => Promise<boolean>; onClose?: () => void;
}) {
  const { actionRpc, runSteamShortcut, Navigation, setMsg, setSelectedManaged, loadManagedLibrary, libPage, libCategory, setLibCategory, libNotes, setLibNotes, openPairing } = ctx;
  const [details, setDetails] = useState<any>(null), [busy, setBusy] = useState('');
  const shown = useRef(String(game?.id || ''));
  shown.current = String(game?.id || '');
  useEffect(() => {
    const id = String(game?.id || ''); if (!id) return;
    // on demand only: opening a page reads its entry once, never while browsing the covers
    void actionRpc('get_catalog_entry', [id], tr('Fiche du jeu', 'Game details'), 20000).catch(() => null).then((fresh: any) => {
      if (shown.current === id && fresh?.id === id) setDetails(fresh);
    });
  }, [game?.id]);
  const entry = { ...game, ...(details || {}), favorite: !!game?.favorite, hidden: !!game?.hidden };
  const installed = !!entry.installed, appId = Number(entry.steam_appid || 0) >>> 0;
  const update = installed && !!(entry.update_available || entry.update_unknown_version);
  const activity = storeGameActivity(entry.id, ctx.torrentJobs, ctx.downloads);
  const actions: Action[] = [installed ? 'play' : 'install', ...(update ? ['update' as const] : []), ...(installed && appId > 0 ? ['steam' as const] : []), 'favorite', 'hide'];
  const openSteam = () => { try { Navigation.Navigate(`/library/app/${appId}`); Navigation.CloseSideMenus?.(); } catch { setMsg(said.error(tr('Page du jeu indisponible', 'Game page unavailable'))); } };
  const pref = async (change: Record<string, unknown>, done: string, label: string) => {
    const r = await actionRpc('set_library_pref', [entry.id, change], label);
    if (!r?.ok) { if (!r?.rpc_error) setMsg(said.error(r?.error || tr('Échec', 'Failed'))); return false; }
    setSelectedManaged?.((old: any) => old && String(old.id) === String(entry.id) ? { ...old, ...change, prefs: { ...(old.prefs || {}), ...change } } : old);
    await loadManagedLibrary(libPage); setMsg(said.ok(done)); return true;
  };
  const run = async (action: Action) => {
    if (busy) return;
    setBusy(action);
    try {
      if (action === 'play') {
        const r = await playCatalogGame(entry, { actionRpc, runSteamShortcut });
        setMsg(r.ok ? said.ok(r.text) : said.error(r.text));
        if (r.repair) await onOpenInstalled(entry);
      } else if (action === 'install') {
        if (activity && activity.blocksInstall !== false) { ctx.setView?.('downloads'); return; }
        await onInstall();
      } else if (action === 'update') {
        // a game with a Steam shortcut is updated from the Catalogue's actions under Steam's Play button; else from its page
        if (appId > 0) openSteam(); else await onOpenInstalled(entry);
      } else if (action === 'steam') openSteam();
      else if (action === 'favorite') await pref({ favorite: !entry.favorite }, entry.favorite ? tr('Retiré des favoris', 'Removed from favourites') : tr('Ajouté aux favoris', 'Added to favourites'), tr('Favoris', 'Favourites'));
      else await pref({ hidden: !entry.hidden }, entry.hidden ? tr('De nouveau dans la liste', 'Back in the list') : tr('Masqué de la liste', 'Hidden from the list'), tr('Liste', 'List'));
    } finally { setBusy(''); }
  };
  const label = (action: Action) => ({
    play: busy === 'play' ? tr('Lancement…', 'Starting…') : tr('Jouer', 'Play'),
    install: activity ? (activity.blocksInstall === false ? tr('Choisir une autre source', 'Choose another source') : tr('Voir le téléchargement', 'See the download')) : busy === 'install' ? tr('Préparation…', 'Preparing…') : tr('Installer', 'Install'),
    update: tr('Mettre à jour', 'Update'),
    steam: tr('Page du jeu', 'Game page'),
    favorite: entry.favorite ? tr('Retirer des favoris', 'Remove from favourites') : tr('Ajouter aux favoris', 'Add to favourites'),
    hide: entry.hidden ? tr('Remettre dans la liste', 'Put back in the list') : tr('Masquer de la liste', 'Hide from the list'),
  })[action];
  // A's word in the legend; a line's place and state in « Pour ce jeu » (the main verb is the button's words alone)
  const verb = (action: Action) => ({ play: tr('Jouer', 'Play'), install: activity ? tr('Voir', 'See') : tr('Installer', 'Install'), update: tr('Mettre à jour', 'Update'), steam: tr('Ouvrir', 'Open'),
    favorite: entry.favorite ? tr('Retirer', 'Remove') : tr('Ajouter', 'Add'), hide: entry.hidden ? tr('Remettre', 'Put back') : tr('Masquer', 'Hide') })[action];
  const place = (action: Action) => ({ play: '', install: '', update: tr('Mise à jour', 'Update'), steam: tr('Page du jeu', 'Game page'), favorite: tr('Favoris', 'Favourites'), hide: tr('Liste du Catalogue', 'Catalog list') })[action];
  const note = (action: Action) => ({ play: '', install: '', update: entry.update_version ? tr(`Version ${entry.update_version} disponible`, `Version ${entry.update_version} available`) : tr('Une nouvelle version est disponible', 'A new version is available'),
    steam: tr('Dans la bibliothèque', 'In your library'), favorite: entry.favorite ? tr('Dans vos favoris', 'In your favourites') : tr('Pas dans vos favoris', 'Not in your favourites'),
    hide: entry.hidden ? tr('Masqué de la liste', 'Hidden from the list') : tr('Visible dans la liste', 'Shown in the list') })[action];
  const state = catalogGameState(entry);
  const saveNote = () => void pref({ notes: libNotes }, tr('Note enregistrée', 'Note saved'), tr('Note', 'Note'));
  const pickCategory = (value: string) => { if (value === (libCategory || '')) return; setLibCategory(value); void pref({ category: value }, value ? tr(`Rangé dans « ${value} »`, `Filed under “${value}”`) : tr('Sans catégorie', 'No category'), tr('Catégorie', 'Category')); };

  // The Quick Access menu has no way to this page (one page of every game, the
  // Catalogue's « Tous les jeux »): its panel rows and their category list were a dead path, and are gone. The page is the
  // full-screen one.
  const TextField = ctx.TextField;
  return <div data-gd-managed-sheet>
    {!ctx.storeMode && <style>{STORE_CSS}</style>}<StoreFilterStyles />
    <StoreGamePresentation key={entry.id} game={entry} enriched={details || undefined} state={state} activity={activity} trailer={ctx.settings?.game_trailer === true} onClose={onClose}
      verbsRef={ctx.managedBackRef} verbs={actions.map((action): SheetVerb => ({ id: action, words: label(action), verb: verb(action), place: place(action), note: note(action),
        disabled: !!busy, onActivate: () => void run(action) }))}
      informationActions={<section data-gd-sheet-organize aria-label={tr('Rangement', 'Organisation')} style={{ display: 'grid', gap: 12, maxWidth: 720, marginBottom: 18 }}>
        <StoreFilterControl label={tr('Catégorie', 'Category')} value={libCategory || ''} defaultValue="" options={categoryChoices.map((id) => ({ data: id, label: id || tr('Aucune', 'None') }))} onChange={pickCategory} />
        <TextField label={tr('Note', 'Note')} value={libNotes} onChange={(e: any) => setLibNotes(e.target.value)} />
        <ControllerGrid items={['save', 'phone']} minItemWidth={200} maxColumns={2} fallbackColumns={2} gap={12} renderItem={(id: string) => id === 'save'
          ? <StoreAction key={id} style={{ width: '100%', minWidth: 0 }} onClick={saveNote}>{tr('Enregistrer la note', 'Save the note')}</StoreAction>
          : <StoreAction key={id} style={{ width: '100%', minWidth: 0 }} onClick={async () => { const r = await openPairing('text', tr('Note du jeu', 'Game note')); if (r?.ok && r.fill?.text) setLibNotes(String(r.fill.text)); }}>{tr('Écrire la note sur le téléphone…', 'Write the note on the phone…')}</StoreAction>} />
      </section>} />
  </div>;
}
