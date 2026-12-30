import { rpcWithTimeout } from './rpc';
import { registerWorker } from './backgroundWorkers';
import { gameOver } from './gameActivity';

/** After GameDeck reloaded (an update installed during a
 * download), direct downloads that depended on a hoster's temporary link came back as errors and waited for the
 * player to ask the same install again from the game's sheet. Forty-five seconds after the plugin starts, when no game
 * holds background work, the backend asks each of them again once — same entry, source and method — and the same job
 * goes on from its files (gamedeck/domains/direct_resume_after_reload.py). */
const worker = registerWorker('direct-resume-after-reload', 'pause', 'takes up direct downloads whose temporary link a reload dropped');
let stopped = true, timer: ReturnType<typeof setTimeout> | null = null;

async function run(attempt = 0): Promise<void> {
  timer = null;
  while (!stopped && worker.held()) { worker.waited(); await gameOver('direct-resume-after-reload', 10_000); }  // The end of the game, not a clock
  if (stopped) return;
  worker.ran();
  let reply: any = null;
  try { reply = await rpcWithTimeout('resume_lost_direct_jobs', [], 180_000); } catch { reply = null; }
  // A refusal that GameSourceHub's rebuild explains (« prépare », « périmée ») is asked again two minutes later.
  if (!stopped && (!reply || reply.deferred || reply.retry) && attempt < 4) timer = setTimeout(() => void run(attempt + 1), reply?.retry ? 120_000 : 30_000);
}

export function startDirectResumeAfterReload(): void { stopped = false; worker.start(); if (!timer) timer = setTimeout(() => void run(), 45_000); }
export function stopDirectResumeAfterReload(): void { stopped = true; worker.stop(); if (timer) clearTimeout(timer); timer = null; }
