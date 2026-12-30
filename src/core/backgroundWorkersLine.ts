/**
 * One line for the Diagnostics screen, from the status of the background workers (`backgroundWorkersStatus()`):
 * how many work, how many are held, and which of them worked while a game was running. Its only dependency is the
 * language of the interface.
 */
import { tr } from './i18n';

export function backgroundWorkersLine(status: any): string {
  const rows: any[] = Array.isArray(status?.workers) ? status.workers.filter((row: any) => row && row.state !== 'stopped') : [];
  if (!rows.length) return tr('Travailleurs de fond : aucun n’est enregistré', 'Background workers: none registered');
  const count = (state: string) => rows.filter((row) => row.state === state).length;
  const inGame = rows.filter((row) => Number(row.runs_in_game) > 0).map((row) => `${row.name} (${Number(row.runs_in_game)})`);
  return tr(`Travailleurs de fond : ${rows.length}, dont ${count('active')} actifs, ${count('held')} suspendus, ${count('idle')} en attente`,
    `Background workers: ${rows.length}, ${count('active')} active, ${count('held')} on hold, ${count('idle')} waiting`)
    + (status?.game_running ? tr(' · un jeu tourne', ' · a game is running') : '')
    + (inGame.length ? tr(` · ont travaillé pendant un jeu : ${inGame.join(', ')}`, ` · worked during a game: ${inGame.join(', ')}`) : tr(' · aucun n’a travaillé pendant un jeu', ' · none worked during a game'));
}
