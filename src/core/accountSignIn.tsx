import { gameRunning, onGameActivity } from './gameActivity';
import { GdButton } from '../ui/gd';
import { useEffect, useState } from 'react';
import { rpcWithTimeout } from './rpc';
import { notify } from '../controllerFiles';
import { qrSvg } from '../controllerPairing';
import { tr } from './i18n';
import { gx } from './gdLook';
// the charter's meta size (16 px times the text scale), written once here
const FS_META = 'var(--gd-fs-meta, calc(16px * var(--cx-text-scale, 1)))';

/** An Epic sign-in a game waits for, as a QR for the player's phone (Ranch
 * Simulator and ContractVille stop on Epic's device sign-in; its page carries a `user_code` and
 * no return address, so any device can complete it while the game waits). The backend hands the address only to this
 * card (gamedeck/core/account_sign_in.py); it is never logged here and leaves with the card. */
type SignIn = { key: string; title: string; url: string; asked_at: number; expires_at: number; hidden?: boolean; no_window?: boolean; hint?: string };
let items: SignIn[] = [];
const listeners = new Set<(rows: SignIn[]) => void>();
const told = new Set<string>();

let say: (title: string, body: string) => void = notify;

async function refreshSignIns(): Promise<SignIn[]> {
  let reply: any = null;
  try { reply = await rpcWithTimeout('get_account_sign_ins', [], 8000); } catch { reply = null; }
  if (!reply || reply.ok === false) return items;
  items = (Array.isArray(reply.items) ? reply.items : []).filter((row: any) => row && typeof row.url === 'string' && row.key && (row.url || row.hidden || row.no_window));
  for (const row of items) {
    const seen = `${row.key}:${row.asked_at}`;
    if (told.has(seen)) continue;
    told.add(seen);
    // A game that runs for minutes without any window, told by the launch watcher.
    if (row.no_window) { say(tr('Jeu sans fenêtre','Game without a window'), tr(`${row.title} tourne depuis plus de 3 minutes sans fenêtre : détails dans le Catalogue.`,`${row.title} has been running for more than 3 minutes without a window: details in the Catalog.`)); continue; }
    say(tr('Connexion Epic demandée','Epic sign-in requested'), row.hidden ? tr(`${row.title} attend une connexion à un compte Epic, sans en montrer le code : détails dans le Catalogue.`,`${row.title} is waiting for an Epic account sign-in without showing its code: details in the Catalog.`)
      : tr(`${row.title} attend une connexion Epic : ouvrir le Catalogue dans le menu rapide pour la faire sur le téléphone.`,`${row.title} is waiting for an Epic sign-in: open the Catalog in the quick access menu to do it on your phone.`));
  }
  listeners.forEach((fn) => { try { fn(items); } catch {} });
  return items;
}

// Asked every 8 s only during the first ten minutes of a game — when a game asks for an Epic sign-in or
// runs without a window (both are told within minutes of its start) — instead of every 8 s for ever.
const WATCH_MS = 10 * 60 * 1000;
export function startAccountSignInWatch(tell: (title: string, body: string) => void = notify): { remove: () => void } {
  say = tell;
  let timer: any = 0, stopAt: any = 0;
  const stop = () => { clearInterval(timer); clearTimeout(stopAt); timer = stopAt = 0; };
  const follow = (running: boolean) => {
    stop();
    void refreshSignIns();
    if (!running) return;
    timer = setInterval(() => void refreshSignIns(), 8000);
    stopAt = setTimeout(stop, WATCH_MS);
  };
  const off = onGameActivity(follow);
  follow(gameRunning());   // a game already running when the plugin loads is watched too
  return { remove: () => { stop(); off(); } };
}

export function AccountSignInCard() {
  const [rows, setRows] = useState<SignIn[]>(items);
  useEffect(() => { listeners.add(setRows); void refreshSignIns(); return () => { listeners.delete(setRows); }; }, []);
  if (!rows.length) return null;
  const close = async (key: string) => {
    try { await rpcWithTimeout('dismiss_account_sign_in', [key], 8000); } catch {}
    void refreshSignIns();
  };
  return <div data-gd-account-sign-in style={{ padding: '8px 12px', display: 'grid', gap: 10 }}>
    {rows.map((row) => <div key={row.key} style={{ display: 'grid', gap: 6, justifyItems: 'center', textAlign: 'center' }}>
      <div style={{ fontWeight: 650 }}>{row.no_window ? tr('Aucune fenêtre','No window') : tr('Connexion Epic','Epic sign-in')} · {row.title}</div>
      {row.no_window
        ? <div style={{ fontSize:FS_META, opacity: 0.85 }}>{row.hint || tr('Le jeu tourne depuis plus de 3 minutes sans avoir ouvert de fenêtre.','The game has been running for more than 3 minutes without opening a window.')}</div>
        : row.hidden
        // The game polls Epic's device sign-in but hides its code: no QR can be made.
        ? <div style={{ fontSize:FS_META, opacity: 0.85 }}>{tr('Ce jeu attend la connexion d’un compte Epic mais n’en montre pas le code : il restera sur un écran noir. Il lui faut un compte Epic relié ; quitter le jeu depuis le menu de Steam.','This game is waiting for an Epic account sign-in but does not show its code: it will stay on a black screen. It needs a linked Epic account; quit the game from the Steam menu.')}</div>
        : <>
          <div style={{ width: 168, height: 168, background: gx.paper, borderRadius: 6 }} dangerouslySetInnerHTML={{ __html: qrSvg(row.url) }} />
          <div style={{ fontSize:FS_META, opacity: 0.8 }}>{tr('Scanner avec le téléphone, se connecter sur la page d’Epic, puis revenir au jeu : il continue tout seul.','Scan with your phone, sign in on Epic’s page, then go back to the game: it carries on by itself.')}</div>
        </>}
      <GdButton style={{ minWidth: 0 }} onClick={() => void close(row.key)}>{tr('Fermer','Close')}</GdButton>
    </div>)}
  </div>;
}
