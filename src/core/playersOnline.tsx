/** « 1 234 joueurs en ligne » / « 1,234 players online » on a game's page: Steam's public count, read by the
 * backend (`get_players_online`, kept ten minutes per game). Asked once when the page opens or shows another game, never
 * again while it stays open; nothing without a Steam AppID. Any failure, or the setting « Joueurs en ligne sur les
 * fiches » off, and the line is simply not there. */
import { useEffect, useState } from 'react';
import { rpcWithTimeout } from './rpc';
import { counted } from './i18n';

type Call = (name: string, args: any[], timeoutMs?: number) => Promise<any>;

/** The count as the console's language writes it, with the word that goes with it; '' for anything that is not a count. */
export function playersOnlineLabel(n: unknown): string {
  const value = typeof n === 'number' ? n : NaN;
  return Number.isSafeInteger(value) && value >= 0 ? counted(value, 'joueur en ligne', 'joueurs en ligne', 'player online', 'players online') : '';
}

/** A Steam AppID (a non-Steam shortcut's own AppID is not one), else 0. */
export const steamAppId = (value: unknown) => { const id = Number(value); return Number.isInteger(id) && id > 0 && id < 2 ** 31 ? id : 0; };

export function PlayersOnline({ appid, call = rpcWithTimeout, style }: { appid: unknown; call?: Call; style?: any }) {
  const id = steamAppId(appid);
  const [label, setLabel] = useState('');
  useEffect(() => {
    setLabel('');
    if (!id) return undefined;
    let alive = true;
    Promise.resolve().then(() => call('get_players_online', [id], 10000))
      .then((r: any) => { if (alive && r?.ok && Number(r.appid) === id) setLabel(playersOnlineLabel(r.count)); }, () => {});
    return () => { alive = false; };
  }, [id]);
  return label ? <p data-gd-players-online style={style}>{label}</p> : null;
}
