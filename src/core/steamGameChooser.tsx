/** The list of « Choisir le jeu sur Steam… »: eight of Steam's games at most, each with its picture and its name, the closest
 * to the title first. The first result takes the focus when the list arrives; « Chercher un autre nom… » asks for other
 * words. A picks one (nothing is written here), B leaves everything as it is. */
import { useEffect, useRef, useState } from 'react';
import { Focusable, ModalRoot } from '@decky/ui';
import { linearRowButton } from '../controllerLinearNav';
import { promptControllerText } from '../controllerModals';
import { safeRpc } from '../steamCatalogRpc';
import { CxStatus, GdButton } from '../ui/gd';
import { showModalWithFocusReturn } from './focusReturn';
import { gx } from './gdLook';
import { tr } from './i18n';
import { takeSteamFocus } from './steamFocus';

export type SteamCandidate = { app_id: number; name: string; image?: string; tiny_image?: string; score?: number };
const META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))', BODY = 'var(--gd-fs-body, calc(18px * var(--cx-text-scale, 1)))';
export const CHOOSER_CSS = `
.gd-pick{display:flex;flex-direction:column;gap:12px;width:100%;min-width:0;color:${gx.text}}
.gd-pick h2{font-size:22px;font-weight:600;line-height:1.25;margin:0}
.gd-pick>p{font-size:${META};color:${gx.dim};line-height:1.4;margin:0}
.gd-pick-list{display:flex;flex-direction:column;gap:4px;max-height:52vh;overflow-y:auto;scrollbar-width:none;padding:4px;margin:0 -4px}
.gd-pick-row{display:grid;grid-template-columns:128px minmax(0,1fr) auto;align-items:center;gap:16px;padding:4px 16px 4px 4px;border-radius:var(--cx-radius,8px);background:${gx.surface};scroll-margin:8px}
.gd-pick-row.gpfocus,.gd-pick-row:focus-visible{background:${gx.surfaceFocus};box-shadow:${gx.ring};outline:none}
.gd-pick-row img,.gd-pick-row i{display:block;width:128px;height:48px;object-fit:cover;border-radius:4px;background:${gx.line}}
.gd-pick-row b{font-size:${BODY};font-weight:500;line-height:1.3;overflow-wrap:break-word;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.gd-pick-row small{font-size:${META};color:${gx.dim};white-space:nowrap}
.gd-pick-foot{display:flex;gap:12px;flex-wrap:wrap}`;

/** What stands at the end of a row: the game linked now, or the very same name; nothing for the others. */
export function candidateNote(item: SteamCandidate, current: number): string {
  if (current && Number(item.app_id) === current) return tr('Associé', 'Linked');
  return Number(item.score || 0) >= 1 ? tr('Même nom', 'Same name') : '';
}
const picture = (item: SteamCandidate) => { const url = String(item.image || item.tiny_image || ''); return /^https:\/\//.test(url) ? url : ''; };

export function SteamGameChooser({ game, first, closeModal, onDone }: { game: any; first?: SteamCandidate[]; closeModal?: () => void; onDone: (picked: SteamCandidate | null) => void }) {
  const [state, setState] = useState<any>(first?.length ? { ok: true, items: first.slice(0, 8), query: '' } : null);
  const settled = useRef(false), asked = useRef(0), list = useRef<HTMLDivElement | null>(null), Root: any = ModalRoot;
  const finish = (picked: SteamCandidate | null) => { if (settled.current) return; settled.current = true; onDone(picked); closeModal?.(); };
  const search = async (query: string) => {
    const mine = ++asked.current; setState(null);
    const reply = await safeRpc('catalog_store_candidates', game.id, query);
    if (mine === asked.current && !settled.current) setState(reply || { ok: false, items: [] });
  };
  useEffect(() => { if (!first?.length) void search(''); return () => { if (!settled.current) { settled.current = true; onDone(null); } }; }, []);
  const items: SteamCandidate[] = state?.items || [], current = Number(state?.current || game.store_appid || 0);
  // The results replace the wait: the first one takes the focus, once per list
  useEffect(() => {
    if (!items.length) return;
    const timer = setTimeout(() => { takeSteamFocus(list.current?.querySelector<HTMLElement>('.gd-pick-row') || null); }, 60);
    return () => clearTimeout(timer);
  }, [state]);
  const other = async () => {
    const typed = await promptControllerText(tr('Nom du jeu sur Steam', 'Name of the game on Steam'), tr('Le nom anglais donne souvent plus de résultats.', 'The English name often finds more.'), String(state?.query || game.title || ''));
    if (typed) void search(typed);
  };
  const say = !state ? tr('Recherche sur Steam…', 'Searching Steam…')
    : state.rate_limited ? tr(`Steam limite les demandes · réessayer dans ${state.retry_after || 30} s`, `Steam is limiting requests · try again in ${state.retry_after || 30} s`)
    : !state.ok ? state.error || tr('Steam ne répond pas', 'Steam is not answering')
    : !items.length ? tr(`Aucun jeu de Steam pour « ${state.query} »`, `No Steam game for “${state.query}”`) : '';
  return <Root closeModal={() => finish(null)} onCancel={() => finish(null)}>
    <Focusable flow-children="column" className="gd-pick" data-gd-steam-chooser={state ? 'ready' : 'busy'}>
      <style>{CHOOSER_CSS}</style>
      <h2>{tr('Choisir le jeu sur Steam', 'Choose the game on Steam')}</h2>
      <p>{tr(`Pour « ${game.title || ''} »`, `For “${game.title || ''}”`)}{state?.query && state.query !== game.title ? tr(` · recherche « ${state.query} »`, ` · searched “${state.query}”`) : ''}</p>
      {say ? <CxStatus tone={!state ? 'busy' : state.ok ? 'info' : 'warn'} label={say}/> : null}
      {items.length ? <Focusable ref={list as any} flow-children="column" className="gd-pick-list">
        {items.map((item) => <Focusable noFocusRing key={item.app_id} className="gd-pick-row" data-gd-steam-app={item.app_id} tabIndex={0} role="button"
          aria-label={[item.name, candidateNote(item, current)].filter(Boolean).join(' · ')} onActivate={() => finish(item)}
          onOKActionDescription={tr('Choisir', 'Choose')} onGamepadFocus={(e: any) => { try { e?.currentTarget?.scrollIntoView?.({ block: 'nearest' }); } catch { /* stays */ } }}>
          {picture(item) ? <img src={picture(item)} alt="" decoding="async" referrerPolicy="no-referrer"/> : <i aria-hidden="true"/>}
          <b>{item.name}</b><small>{candidateNote(item, current)}</small>
        </Focusable>)}
      </Focusable> : null}
      <Focusable flow-children="row" className="gd-pick-foot" onButtonDown={linearRowButton}>
        <GdButton style={{ width: 'auto', minWidth: 0 }} onClick={() => void other()}>{tr('Chercher un autre nom…', 'Search another name…')}</GdButton>
        <GdButton style={{ width: 'auto', minWidth: 0 }} onClick={() => finish(null)}>{tr('Annuler', 'Cancel')}</GdButton>
      </Focusable>
    </Focusable>
  </Root>;
}

export function chooseSteamGame(game: any, first?: SteamCandidate[], hint?: Element | null): Promise<SteamCandidate | null> {
  return new Promise((resolve) => {
    try { showModalWithFocusReturn(<SteamGameChooser game={game} first={first} onDone={resolve}/>, hint); }
    catch (e) { console.error('[GameDeck] steam game chooser', e); resolve(null); }
  });
}
