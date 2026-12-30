import { gameRunning, steamUiIdle } from './gameActivity';
import { registerTelemetrySource } from './frontendTelemetry';

/**
 * The background workers of the interface, and the one guard that holds them while a game runs.
 *
 * A dozen workers start with the plugin — catalogue warm-up, Steam population, presentation repair, deferred
 * artwork, media prefetch, notifier, resume watch, Steam menu scan, and the scanners of Steam's pages. Each asked
 * « is a game running? » on its own and nothing said which of them was working, or held, at a given time. Each now
 * registers under a name with what it does in game, asks the registry before working, and tells it when it worked:
 * the diagnostic lists them with their state and counts what ran while a game was running.
 *
 * What a worker does while a game runs:
 * - `pause`: nothing;
 * - `front`: nothing unless Steam's own window is in front of the game (its page is being looked at);
 * - `slow`: goes on at a slower pace, which the worker chooses with `inGame`;
 * - `run`: unchanged — it is needed in game.
 */
export type InGame = 'pause' | 'front' | 'slow' | 'run';

type Entry = {
  name: string; inGame: InGame; note: string;
  runs: number; runsInGame: number; held: number; lastRun: number; lastHeld: number; last: '' | 'run' | 'held'; game: boolean; stopped: boolean;
};

export interface Worker {
  /** The guard: true when the worker must do nothing now. `doc`: the Steam document it works in (policy `front`). */
  held(doc?: Document | null): boolean;
  /**
   * Whether a game runs — for a worker that only slows down, or goes on. Never holds it.
   * With the Steam document it works in (or `null` for the plugin's own): whether it is under the game, that is
   * a game runs and that window is not in front.
   */
  inGame(doc?: Document | null): boolean;
  /** A piece of work was done. */
  ran(): void;
  /** The worker was held by something else than a game (the player is navigating, a page is hidden…). */
  waited(): void;
  stop(): void;
  /** A worker that was stopped starts again (the plugin's start-up after a stop). */
  start(): void;
}

const workers = new Map<string, Entry>();

export function registerWorker(name: string, inGame: InGame, note: string): Worker {
  const entry: Entry = { name, inGame, note, runs: 0, runsInGame: 0, held: 0, lastRun: 0, lastHeld: 0, last: '', game: false, stopped: false };
  workers.set(name, entry);  // a worker started again (plugin reloaded, page mounted again) takes its name back
  const hold = () => { entry.held++; entry.lastHeld = Date.now(); entry.last = 'held'; return true; };
  return {
    held(doc) {
      if (entry.inGame === 'front') {
        const idle = steamUiIdle(doc);
        entry.game = idle;  // with Steam in front the worker is not under the game
        return idle ? hold() : false;
      }
      entry.game = gameRunning();
      return entry.inGame === 'pause' && entry.game ? hold() : false;
    },
    inGame(doc) { entry.game = doc === undefined ? gameRunning() : steamUiIdle(doc); return entry.game; },
    ran() { entry.runs++; entry.lastRun = Date.now(); entry.last = 'run'; if (entry.game) entry.runsInGame++; },
    waited() { hold(); },
    stop() { entry.stopped = true; },
    start() { entry.stopped = false; },
  };
}

function stateOf(entry: Entry): 'stopped' | 'held' | 'active' | 'idle' {
  if (entry.stopped) return 'stopped';
  return entry.last === 'held' ? 'held' : entry.last === 'run' ? 'active' : 'idle';  // what it did last, not two clocks
}

/** For the diagnostic: every worker, what it does in game, its state and its counters. */
export function backgroundWorkersStatus() {
  const now = Date.now(), rows = [...workers.values()].map((entry) => ({
    name: entry.name, in_game: entry.inGame, note: entry.note, state: stateOf(entry),
    runs: entry.runs, runs_in_game: entry.runsInGame, held: entry.held,
    last_run_s: entry.lastRun ? Math.round((now - entry.lastRun) / 1000) : null,
    last_held_s: entry.lastHeld ? Math.round((now - entry.lastHeld) / 1000) : null,
  }));
  const count = (state: string) => rows.filter((row) => row.state === state).length;
  return { game_running: gameRunning(), active: count('active'), held: count('held'), idle: count('idle'), stopped: count('stopped'), workers: rows };
}

registerTelemetrySource('background_workers', backgroundWorkersStatus);
