import { useEffect } from 'react';
import { takeFirstSteamFocus, takeSteamFocus } from './core/steamFocus';
import { drawnNeighbour, drawnNeighbours, sameStop } from './core/steamGeometryNav';
import { DIR_LEFT, DIR_RIGHT, linearRowCandidates, moveLinearRow } from './controllerLinearNav';
import { registerTelemetrySource } from './core/frontendTelemetry';
import { traceUi } from './core/uiTrace';
import { onCapture, take } from './core/inputBus';
import { describe } from './core/uiTraceDescribe';
import { findRenderedNativePrimary } from './steamCatalogNativeDom';
import { keepAboveLegend } from './core/legendClearance';

const DIR_UP = 9, DIR_DOWN = 10;

function transferLive(root:HTMLElement):boolean{return root.classList.contains('gd-managed-native-transfer-live');}
function taggedNativePrimary(root:HTMLElement):HTMLElement|null{
  try{const tagged=root.ownerDocument.querySelector<HTMLElement>('[data-gamedeck-native-install="1"]');if(tagged&&tagged.isConnected&&!root.contains(tagged))return tagged;}catch{}
  const found=findRenderedNativePrimary(root);return found&&!root.contains(found)?found:null;
}
function belowTransfer(root:HTMLElement):HTMLElement[]{
  let bottom=0;try{bottom=root.getBoundingClientRect().bottom;}catch{}
  return drawnNeighbours(root,1,{skip:(el)=>{if(root.contains(el)||el.closest('[data-gamedeck-native-companion-host="1"]'))return true;if(el.matches('[data-gamedeck-native-install="1"]')||el.closest('[data-gamedeck-native-install="1"]'))return true;try{return el.getBoundingClientRect().top<bottom-6;}catch{return true;}}});
}
export const pageNavStatus = { handoffs: 0 };
registerTelemetrySource('steam_page_nav', () => ({ ...pageNavStatus }));

const stop = (evt: any, into?: HTMLElement | null) => take(evt, 'steamCatalogPageNav', into);

/** First focusable of the first (dir=1) or last (dir=-1) GameDeck row of ``root``. */
function edgeAction(root: HTMLElement, fromBelow: boolean): HTMLElement | null {
  const rows = Array.from(root.querySelectorAll<HTMLElement>('[data-gamedeck-linear-actions="1"]'));
  const row = fromBelow ? rows[rows.length - 1] : rows[0];
  return row ? linearRowCandidates(row)[0] || null : null;
}

/**
 * Controller contract of a GameDeck block on Steam's game page (no nested Focusable):
 * ←/→ inside an action row and ↑/↓ across the block's edges resolved from
 * what is drawn: Jouer ↓ GameDeck row ↓ next Steam control, and back up the same way.
 * Inside the block (several GameDeck rows) Steam keeps its own navigation.
 */
export function pageNavButton(root: HTMLElement, evt: any): void {
  const b = Number(evt?.detail?.button ?? -1);
  const target = evt?.target as HTMLElement | null;
  if (!target || typeof target.closest !== 'function') return;
  if (root.contains(target)) {
    const row = target.closest<HTMLElement>('[data-gamedeck-linear-actions="1"]');
    if (b === DIR_LEFT || b === DIR_RIGHT) { if (row && root.contains(row)) moveLinearRow(row, target, b, evt); return; }
    if (b !== DIR_UP && b !== DIR_DOWN) return;
    const origin = row && root.contains(row) ? row : target;
    const dir = b === DIR_DOWN ? 1 : -1;
    if(transferLive(root)&&row){
      if(b===DIR_UP){
        const play=taggedNativePrimary(root);
        const ok=!!play&&takeSteamFocus(play,true);
        traceUi('fiche Steam · transfert → action Steam',ok?'focus pris':'refusé → navigation dessinée');
        if(ok){pageNavStatus.handoffs++;stop(evt);return;}
      }else{
        const candidates=belowTransfer(root);
        const ok=takeFirstSteamFocus(candidates);
        traceUi('fiche Steam · transfert → contenu Steam',`${ok?'focus pris':'aucun accepté → navigation dessinée'} · candidats: ${candidates.slice(0,4).map(describe).join(' ; ')||'aucun'}`);
        if(ok){pageNavStatus.handoffs++;stop(evt);return;}
      }
    }
    if (drawnNeighbour(origin, dir, { scope: root })) { traceUi('fiche Steam · rangée GameDeck voisine', 'navigation Steam'); return; }
    // Prefer Steam's real Play action when leaving upward. Third-party badges/widgets can
    // sit hundreds of pixels above the page and must never become GameDeck's vertical
    // neighbour just because Steam's React order is unusual. Otherwise keep only nearby
    // drawn controls; when none is plausible, let Steam handle the direction natively.
    const skip = (el: HTMLElement) => root.contains(el);
    const nearby = drawnNeighbours(origin, dir, { skip }).filter((el) => {
      try {
        const a=origin.getBoundingClientRect(),r=el.getBoundingClientRect();
        const gap=dir<0?a.top-r.bottom:r.top-a.bottom;
        return gap>=-8&&gap<=360;
      } catch { return false; }
    });
    const play = dir<0 ? findRenderedNativePrimary(root) : null;
    const candidates = play && !root.contains(play) ? [play, ...nearby.filter((x)=>x!==play)] : nearby;
    const ok = takeFirstSteamFocus(candidates);
    traceUi('fiche Steam · sortie de la rangée GameDeck', `${ok ? 'focus pris' : 'aucun accepté → navigation Steam'} · candidats: ${candidates.slice(0, 4).map(describe).join(' ; ') || 'aucun'}`);
    if (ok) { pageNavStatus.handoffs++; stop(evt); }
    return;
  }
  if (b !== DIR_UP && b !== DIR_DOWN) return;
  if(transferLive(root)){
    const play=taggedNativePrimary(root);
    if(b===DIR_DOWN&&play&&sameStop(play,target)){
      const dest=edgeAction(root,false),ok=!!dest&&takeSteamFocus(dest,true);
      traceUi('fiche Steam · action Steam → transfert',ok?'focus pris':'refusé → navigation Steam');
      if(ok){pageNavStatus.handoffs++;stop(evt,dest);}return;
    }
    if(b===DIR_UP){
      const below=belowTransfer(root).slice(0,6);
      if(below.some((edge)=>sameStop(edge,target))){
        const dest=edgeAction(root,true),ok=!!dest&&takeSteamFocus(dest,true);
        traceUi('fiche Steam · contenu Steam → transfert',ok?'focus pris':'refusé → navigation Steam');
        if(ok){pageNavStatus.handoffs++;stop(evt,dest);}return;
      }
    }
  }
  // Steam side: the control drawn right above (↓) or right below (↑) enters the block.
  try {
    const t = target.getBoundingClientRect(), p = root.getBoundingClientRect();
    const gap = b === DIR_UP ? t.top - p.bottom : p.top - t.bottom;
    if (gap < -4 || gap > 360) return;
  } catch { return; }
  // The nearest drawn element can be an empty Steam section that never holds focus:
  // the focused control only has to be among the few drawn right next to the block.
  const edges = drawnNeighbours(root, b === DIR_UP ? 1 : -1, { skip: (el) => root.contains(el) }).slice(0, 3);
  if (!edges.some((edge) => sameStop(edge, target))) return;
  const dest = edgeAction(root, b === DIR_UP);
  const ok = !!dest && takeSteamFocus(dest, true);
  traceUi('fiche Steam · entrée dans la rangée GameDeck', ok ? 'focus pris' : 'refusé → navigation Steam');
  if (ok) { pageNavStatus.handoffs++; stop(evt, dest); }
}

export function useGameDeckPageNav(ref: { current: HTMLElement | null }) {
  useEffect(() => {
    const root = ref.current, doc = root?.ownerDocument;
    if (!root || !doc) return;
    const onButton = (evt: any) => pageNavButton(root, evt);
    // Steam scrolls the focused control after the focus moves: the block is checked on the next frame and once more.
    let timer: any = 0;
    const onFocus = () => { clearTimeout(timer); doc.defaultView?.requestAnimationFrame?.(() => keepAboveLegend(root)); timer = setTimeout(() => keepAboveLegend(root), 300); };
    root.addEventListener('focusin', onFocus);
    const off = onCapture(doc, 'vgp_onbuttondown', onButton, 'steamCatalogPageNav');
    return () => { off(); root.removeEventListener('focusin', onFocus); clearTimeout(timer); };
  }, []);
}
