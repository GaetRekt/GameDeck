import { useEffect, useRef } from 'react';

/** The look's tokens a GameDeck screen carries on its root (ui/console.tsx useLook, ControllerScreen): copied to the window. */
const LOOK_TOKENS = ['--cx-ink', '--cx-raised', '--cx-surface', '--cx-surface-focus', '--cx-line', '--cx-text', '--cx-dim', '--cx-accent', '--cx-on-accent',
  '--cx-place', '--cx-ok', '--cx-warn', '--cx-error', '--cx-live', '--cx-on-live', '--cx-ring', '--cx-ring-art', '--cx-text-scale', '--cx-motion', '--cx-density'];
/** The install window is drawn in a portal of Steam's modal. Opened from the Catalogue, it wears the Catalogue's look (palettes,
 * 23/12: GameDeck's place, the console's look or GameDeck's own), copied from the Catalogue's root while it is open; opened
 * from a page of Steam's, it wears that page's (the window's tag of the look), one hue per screen. The same with and without
 * a theme; nothing is read from Steam's controls nor from another plugin, nothing of theirs is patched. */
export function InstallDialogTheme() {
  const anchor = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const root = anchor.current?.closest<HTMLElement>('.gd-install-layout'), doc = root?.ownerDocument, win = doc?.defaultView;
    if (!root || !doc || !win) return undefined;
    root.dataset.gdPalette = 'dark';   // one palette, the console's
    const screen = doc.querySelector<HTMLElement>('[data-gd-store-shell]');
    if (!screen) return undefined;
    const copy = () => {
      const style = win.getComputedStyle(screen);
      for (const key of LOOK_TOKENS) { const value = style.getPropertyValue(key).trim(); if (value) root.style.setProperty(key, value); else root.style.removeProperty(key); }
    };
    copy();
    const observer = new win.MutationObserver(copy);
    observer.observe(screen, { attributes: true, attributeFilter: ['style'] });
    return () => { observer.disconnect(); for (const key of LOOK_TOKENS) root.style.removeProperty(key); };
  }, []);
  return <span hidden ref={anchor} />;
}
