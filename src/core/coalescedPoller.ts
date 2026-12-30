/** One timer and one asynchronous task per mounted Steam surface.
 * Wake storms are coalesced; a wake received during a slow RPC schedules exactly
 * one follow-up instead of creating one timer per event.
 */
export function createCoalescedPoller(task: () => Promise<number>, wakeMs = 75) {
  let alive = true, running = false, pending = false;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let dueAt = 0;
  const arm = (delay: number, onlyEarlier = false) => {
    if (!alive) return;
    const wait = Math.max(0, delay);
    const deadline = Date.now() + wait;
    // An event storm must never postpone an earlier timer indefinitely.
    if (onlyEarlier && timer !== null && dueAt <= deadline) return;
    if (timer !== null) clearTimeout(timer);
    dueAt = deadline;
    timer = setTimeout(() => { timer = null; dueAt = 0; void execute(); }, wait);
  };
  const execute = async () => {
    if (!alive) return;
    if (running) { pending = true; return; }
    running = true;
    let delay = 5000;
    try {
      const next = await task();
      if (Number.isFinite(next) && next >= 0) delay = next;
    } catch { /* keep the polling lane alive on transient backend failures */ }
    finally {
      running = false;
      if (alive) { const urgent = pending; pending = false; arm(urgent ? wakeMs : delay); }
    }
  };
  return {
    start: () => arm(0),
    wake: () => { if (running) pending = true; else arm(wakeMs, true); },
    stop: () => { alive = false; pending = false; if (timer !== null) clearTimeout(timer); timer = null; dueAt = 0; },
  };
}
