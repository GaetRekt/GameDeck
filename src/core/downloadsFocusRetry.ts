import { onCapture } from './inputBus';
/** Bounded navigation retries cannot outlive the panel or a newer user input. */
export function downloadsFocusRetry(doc: Document, usable: () => boolean) {
  const win = doc.defaultView!, frames = new Set<number>();
  let alive = true, generation = 0;
  const cancel = () => {
    generation++; frames.forEach(id => win.cancelAnimationFrame(id));
    frames.clear();
  };
  const frame = (task: () => boolean, attempts = 1) => {
    const token = generation;
    const run = (left: number) => {
      const id = win.requestAnimationFrame(() => {
        frames.delete(id);
        if (!alive || token !== generation || !usable()) return;
        try { if (!task() && left > 1) run(left - 1); } catch { /* Detached Steam node. */ }
      }); frames.add(id);
    }; if (alive) run(Math.min(3, Math.max(1, attempts)));
  };
  const off = onCapture(doc, ['vgp_onbuttondown','keydown','pointerdown'], cancel, 'downloadsFocusRetry');
  return { frame, remove: () => { alive = false; cancel(); off(); } };
}
