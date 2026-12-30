/** « Animations réduites » of the console, for what moves by itself (the Catalogue's rotating
 * hero, a game page's trailer). ConsoleDeck › Apparence writes `--cx-motion: 0` on the root of every Steam window (defines it at 1); the system's `prefers-reduced-motion` says the same. Either one stops the movement; without ConsoleDeck
 * nor the theme, the variable is absent and only the system's choice counts. No import: a bench hands it over as it is. */
export function consoleMotionOff(doc?: Document | null): boolean {
  const d: any = doc ?? (globalThis as any).document;
  const win: any = d?.defaultView ?? globalThis;
  try { if (win?.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches) return true; } catch { /* no media query here */ }
  try {
    const root = d?.documentElement;
    const value = root && win?.getComputedStyle ? String(win.getComputedStyle(root).getPropertyValue('--cx-motion') || '').trim() : '';
    return value !== '' && Number(value) === 0;
  } catch { return false; }
}
