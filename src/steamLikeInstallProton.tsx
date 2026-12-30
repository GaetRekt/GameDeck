import { useEffect, useState } from 'react';
import { releaseRunsOn, setGameSoldForLinux } from './core/releasePresentationEvidence';
import { call } from './steamLikeShared';
import { tr } from './core/i18n';

/** What a Windows game will meet under Linux, said before « Installer »: the Proton it will start with, the anti-cheat it
 * is known to carry (AreWeAntiCheatYet) and its ProtonDB rating — each only when known (backend: core/install_proton_facts.py).
 * Asked once per game when the step opens, never per press; nothing is drawn while the answer is missing. */
export type ProtonFacts = { tool?: string; anticheat?: { status?: string; anticheats?: string[] } | null; protondb?: { tier?: string; total?: number } | null };

const STATUS: Record<string, [string, string]> = {
  Supported: ['autorisé sous Linux par l’éditeur', 'allowed on Linux by the publisher'],
  Running: ['démarre sous Linux', 'runs on Linux'],
  Planned: ['prévu sous Linux par l’éditeur', 'planned for Linux by the publisher'],
  Broken: ['ne marche pas sous Linux : le jeu en ligne peut être refusé', 'does not work on Linux: online play may be refused'],
  Denied: ['refusé sous Linux par l’éditeur : le jeu en ligne sera refusé', 'refused on Linux by the publisher: online play will be refused'],
};
const TIER: Record<string, [string, string]> = {
  platinum: ['Platine', 'Platinum'], gold: ['Or', 'Gold'], silver: ['Argent', 'Silver'], bronze: ['Bronze', 'Bronze'],
  borked: ['Ne marche pas', 'Borked'], native: ['Natif', 'Native'], pending: ['En attente de rapports', 'Awaiting reports'],
};

/** The three lines, in words: [label, value, warn]; a fact that is not known gives no line. */
export function protonFactLines(facts: ProtonFacts | null): Array<[string, string, boolean]> {
  if (!facts) return [];
  const out: Array<[string, string, boolean]> = [];
  if (facts.tool) out.push([tr('Proton prévu', 'Planned Proton'), String(facts.tool), false]);
  const ac = facts.anticheat, names = (ac?.anticheats || []).filter(Boolean).slice(0, 3).join(', '), said = STATUS[String(ac?.status || '')];
  if (names && said) out.push([tr('Anti-triche', 'Anti-cheat'), `${names} · ${tr(said[0], said[1])}`, ['Broken', 'Denied'].includes(String(ac?.status))]);
  const tier = TIER[String(facts.protondb?.tier || '')], total = Number(facts.protondb?.total || 0);
  if (tier) out.push(['ProtonDB', tr(tier[0], tier[1]) + (total > 0 ? tr(` · ${total} rapport${total > 1 ? 's' : ''}`, ` · ${total} report${total > 1 ? 's' : ''}`) : ''), facts.protondb?.tier === 'borked']);
  return out;
}

export function InstallProtonFacts({ source, steamAppId, title, game }: { source: any; steamAppId: number; title: string; game?: any }) {
  const windows = releaseRunsOn(source) === 'windows';
  const gameId = String(game?.installed_game_id || ''), known = game?.protondb && typeof game.protondb === 'object' ? game.protondb : null;
  const [facts, setFacts] = useState<ProtonFacts | null>(null);
  useEffect(() => {
    let alive = true; setFacts(null);
    if (windows) void call('get_install_proton_facts', Number(steamAppId) || 0, String(title || ''), gameId, known).then((r: any) => { if (alive && r?.ok) setFacts(r); }).catch(() => {});
    return () => { alive = false; };
  }, [windows, steamAppId, title, gameId]);
  const lines = windows ? protonFactLines(facts) : [];
  if (!lines.length) return null;
  return <div className="gd-install-proton" role="group" aria-label={tr('Sous Linux', 'On Linux')} data-gd-install-proton>
    {lines.map(([label, value, warn]) => <div key={label} className="gd-install-proton-line" data-warn={warn || undefined}><span>{label}</span><strong>{value}</strong></div>)}
  </div>;
}

/** The systems Steam sells the question's game for (its store page, read once per question): a release « for Linux » of a
 * game sold for Windows only is then said « Windows · Wine fourni », never a Linux port (releaseRunsOn). */
export function useGameSoldForLinux(steamAppId: number) {
  const [, setSoldKnown] = useState(0);
  useEffect(() => {
    let alive = true; const aid = Number(steamAppId) >>> 0; setGameSoldForLinux(undefined);
    if (aid) void Promise.resolve().then(() => call('get_steam_localized_metadata', aid, 'english')).then((r: any) => {
      const on = r?.presentation?.steam_platforms;
      if (alive && r?.ok && r.app_id === aid && on && typeof on.linux === 'boolean') { setGameSoldForLinux(on.linux); setSoldKnown((n) => n + 1); }
    }).catch(() => {});
    return () => { alive = false; setGameSoldForLinux(undefined); };
  }, [steamAppId]);
}
